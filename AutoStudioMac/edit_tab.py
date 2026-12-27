"""AutoStudio local editor: original media and CapCut projects stay untouched."""
import bisect, copy, io, json, math, os, queue, re, shutil, sys, threading, time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk, font
from PIL import Image, ImageTk, ImageFilter, ImageOps, ImageDraw, ImageFont, ImageEnhance, ImageChops

import edit_render as core
import edit_ocr
import workdir
import tools
import osx
import theme as T
import edit_timeline as TLm
import edit_stream
import edit_ask
import edit_fontpick
import edit_fonts
import edit_adjust
import edit_color_ui
import edit_beats
import edit_templates_ui
import edit_stab
import edit_names
import edit_blend
import edit_fx
import edit_vfx
import edit_keyframes
import edit_mask
import edit_slider
import edit_silence
import edit_textdraw
import edit_attrs
import edit_shapes
import notifysound
import edit_keys
import edit_track
import edit_dragscroll
import edit_icons
import edit_tabs
import edit_projects
import lowmem

# Mau + chu lay tu theme.py (dung chung voi cac tab khac, doi o tab «Giao dien» la Edit doi theo)
BG=T.BG; PANEL=T.PANEL; PANEL2=T.PANEL2; INPUT=T.INPUT; WHITE=T.TEXT; MUTED=T.MUTED; MINT=T.ACCENT; BORDER=T.BORDER
# Giao dien kieu CapCut PC: nen den xam, khung tach nhau bang khe toi (khong vien mau), thanh tren gon: Tep / Tu dung · ten dong thoi gian · Xuat
BG=T.EDIT["BG"]; PANEL=T.EDIT["PANEL"]; PANEL2=T.EDIT["PANEL2"]; INPUT=T.EDIT["INPUT"]; BORDER=T.EDIT["BORDER"]; MINT=T.EDIT["ACCENT"]      # xam toi + xanh ngoc nhu CapCut / CatCut
PLAYHEAD="#f4f4f6"              # vach phat trang manh nhu CatCut
def Switch(parent,text,var,**kw):return T.Switch(parent,text,var,accent=MINT,**kw)
def SeekBar(parent,**kw):return T.SeekBar(parent,colors=(MINT,MINT),**kw)
FRAME=T.mix(PANEL,"#ffffff",.06)                   # vien mong cua khung lon (thay vien hong)
UI=osx.UI
HEAD_SLOT=22                    # be rong moi o nut (an / khoa / tat tieng) o dau hang
HANDLE_W=9                      # be rong tay nam o hai dau doan dang chon
TL_X=108                       # be rong cot dau hang cua timeline (px): bieu tuong loai hang + khoa / an / tat tieng (nhu CatCut, khong ghi ten)
LANE_ICONS=("video","image","blur","text","music")
FONT=T.FONT; FONTB=T.FONTB; FONTS=T.FONTS; CAPTION=(UI,10,"bold")
SHP_FIELDS=("shp_t","shp_fill","shp_fill2","shp_gdir","shp_line","shp_lw","shp_rad")      # o rieng cua lop hinh ve 2D (xem edit_shapes)
ADJ_FIELDS=("adj_flt","adj_flta","adj_br","adj_ct","adj_sa","adj_wm","adj_hu","adj_fi","adj_fo","adj_turn")+tuple("adj_"+k for k in edit_fx.KEYS)+("adj_vfx","adj_vfxa","adj_vfxs","adj_tr","adj_trd")      # o chinh mau / bo loc / mo dan / xoay cua clip (xem edit_adjust)
TTS_AUTO="Giọng đang chọn ở tab Lồng tiếng"
KINDS={"blur":"Che mờ","image":"Ảnh / logo","video":"Video chồng","text":"Chữ / SRT","audio":"Âm thanh"}

MIN_TL_ZOOM=.25  # Cho phép thu ra ngoài điểm kết thúc, không kéo giãn clip.
MIN_SPAN=.3      # phong het co nhu CapCut: 1 khung hinh (30 fps) rong co 200 px

def timeline_window(total,left,zoom,anchor,factor=1.):
    """Return new viewport with the playhead anchored at the same fraction."""
    total=max(.1,float(total))
    old=max(min(MIN_SPAN,total),total/max(MIN_TL_ZOOM,zoom))
    left=core.clamp(left,0,max(0,total-old))
    u=core.clamp((anchor-left)/old,0,1)
    zoom=core.clamp(zoom*factor,MIN_TL_ZOOM,max(1,total/MIN_SPAN))
    span=max(min(MIN_SPAN,total),total/zoom)
    return zoom,core.clamp(anchor-u*span,0,max(0,total-span)),span

WHEEL_STEP=1.3       # moi nac Ctrl + lan chuot phong / thu bay nhieu lan (nho hon phim Z / X cho de can)
IME_AWARE=os.name=="nt"      # chi Windows moi co bo go (Telex / VNI) chen vao giua ban phim va ung dung


def ime_enable(widget,on):
    """Set IME only on this Tk HWND, plus the native wrapper for a toplevel."""
    if os.name!="nt":return False
    try:
        import ctypes
        from ctypes import c_void_p,c_uint,c_int
        u=ctypes.WinDLL("user32");m=ctypes.WinDLL("imm32")
        u.GetParent.argtypes=[c_void_p];u.GetParent.restype=c_void_p
        m.ImmAssociateContextEx.argtypes=[c_void_p,c_void_p,c_uint];m.ImmAssociateContextEx.restype=c_int
        hwnd=widget.winfo_id()
        handles=(hwnd,u.GetParent(hwnd)) if widget is widget.winfo_toplevel() else (hwnd,)
        # IACE_CHILDREN skips the given HWND itself and misses children created
        # later. On a normal Tk window keyboard focus can be on the wrapper.
        results=[m.ImmAssociateContextEx(handle,None,0x10 if on else 0)
                 for handle in dict.fromkeys(handles) if handle]
        return bool(results) and all(results)
    except (OSError,AttributeError,tk.TclError):return False


TRACK_STEP=26        # moi nac lan chuot cuon cac hang bay nhieu pixel
ZOOM_STEP=2.         # moi lan bam + Z / − X (hoac phim Z / X): gap doi / chia doi nhu CapCut
ARROW_OWN=("TScale","Scale","TCombobox","Listbox","Treeview","TSpinbox","Spinbox","TScrollbar","Scrollbar","TNotebook")      # cac o tu dung phim mui ten: de yen
TINY_PX=2.6          # hop hep hon nay ve gop thanh dai (nhanh, giong CapCut khi thu nho het co); phong to de thay tung cau
PLAY_SPAN=90.        # giay tieng tron moi lan (tron nhanh ~2-3 giay du dat vach o dau hay cuoi video dai); het doan thi tu tron doan ke tiep
PLAY_AHEAD=14.       # bat dau tron doan ke tiep truoc khi het doan hien tai chung nay giay

def _toggle_horizontal(clips):
    """A mix of flipped and unflipped clips becomes uniformly flipped."""
    turn_on=any("h" not in str(c.get("flip") or "") for c in clips)
    for c in clips:
        flags=("h" if turn_on else "")+("v" if "v" in str(c.get("flip") or "") else "")
        if flags:c["flip"]=flags
        else:c.pop("flip",None)
    return turn_on


class Page(tk.Frame):
    UI_COLORS=dict(BG=BG,PANEL=PANEL,PANEL2=PANEL2,TEXT=WHITE,MUTED=MUTED,ACCENT=MINT)
    play_start=None;_ctab=None;_streams=None;_stream_off=False;_stream_last=None;rendering=False;_lock_until=0.;_export_jobs=1;_group_selection=frozenset();_multi=None;_marquee_rect=None        # mac dinh (Tk that bao loi khi doc thuoc tinh chua co)
    JUMP_FRAMES=10                       # ← / → (khong Shift): nhay bay nhieu khung, mac dinh 10 nhu CapCut (Cai dat > Chinh sua > "Tien hoac lui nhieu khung hinh"); Shift + ← / → = nhich dung 1 khung
    JUMP_MAX=600
    AUTOSAVE_MS=8000                     # tu luu ban dung moi 8 giay (chi ghi khi co thay doi) - thoat app / sap nguon / dang xuat van khong mat ban dung
    # Thanh keo bong nho thay o go so: ten o -> (thap, cao, buoc, dinh dang, giua (hai chieu) hoac None, mac dinh khi bam dup, ap truc tiep len khung xem khi keo)
    GLOSS={"adj_br":(-100,100,1,"%d",0,0,True),"adj_ct":(-100,100,1,"%d",0,0,True),"adj_sa":(-100,100,1,"%d",0,0,True),"adj_wm":(-100,100,1,"%d",0,0,True),"adj_hu":(-100,100,1,"%d",0,0,True),
           **{"adj_"+k:(0,100,1,"%d",None,0,True) for k in edit_fx.KEYS},"adj_flta":(0,100,1,"%d",None,100,True),"adj_vfxa":(0,100,1,"%d",None,edit_vfx.DEFAULT_AMOUNT,True),"adj_vfxs":(edit_vfx.SPEED_MIN,edit_vfx.SPEED_MAX,.05,"%.2f×",None,1.,True),"adj_trd":(edit_vfx.TRD_MIN,edit_vfx.TRD_MAX,.05,"%.2fs",None,.5,True),
           "adj_fi":(0,30,.1,"%.1fs",None,0,True),"anim_di":(.1,3,.05,"%.2fs",None,.5,False),"anim_do":(.1,3,.05,"%.2fs",None,.4,False),"adj_fo":(0,30,.1,"%.1fs",None,0,True),
           "zoom":(10,400,1,"%d%%",None,100,True),"ox":(-100,100,1,"%d%%",0,0,True),"oy":(-100,100,1,"%d%%",0,0,True),
           "gain":(0,core.VOICE_GAIN_MAX,.05,lambda v:"%d%%"%round(v*100),None,None,False),"size":(1,28,.1,"%g",None,4.8,True),"semitones":(-12,12,.5,"%+.1f",0,0,False)}
    SPEED_CLIP=(.25,.5,.75,1.,1.5,2.,3.,4.)         # nut toc do kieu CapCut (clip hang Video)
    SPEED_VOICE=(.5,.75,1.,1.25,1.5,2.)             # nut toc do cua lop am thanh (so voi toc do goc cua tep)
    SLIDERS={"opacity":(0,100,"%d%%"),"rot":(-180,180,"%d°"),"strength":(1,35,"%d"),"bg_round":(0,100,"%d%%")}       # Độ mờ lớp / độ mờ che mờ: thanh kéo thay cho ô gõ số (lo, hi, định dạng chữ hiện bên trái)
    def __init__(self,parent,app):
        super().__init__(parent,bg=BG)
        self.app=app; self.src_path=None; self.p={"clips":[],"audio":[],"layers":[],"size":next(iter(core.SIZES)),"fps":30,"source_gain":.25}
        self.sel=None; self.t=0.; self.drag=None; self.undo=[]; self.redo=[]; self.dirty=False
        self.keys=edit_keys.load()                                   # phim tat (gan lai duoc o «⌨ Phím tắt»)
        self.tl_tabs=[edit_tabs.new_tab(edit_tabs.BASE+" 1")];self.tl_i=0       # nhieu dong thoi gian: tab dang mo giu ban dung song o self.p
        self._key_tips={}
        self.jump_frames=self._load_jump()
        self.frame=None;self.photo=None;self.frame_key=None;self.q=queue.Queue();self.busy_frame=False
        self.play_start=None;self.play_token=None;self.play_end=None;self.play_next=None;self.play_mixing=False;self.play_proj=None;self.play_ff=None;self._audio=None;self._audio_file=None;self.play_from=0.;self._ctab=None;self._streams=None;self._stream_off=False;self.cancel=None;self.rendering=False;self._lock_until=0.
        self.scan_token=None;self.suggestions=[];self.suggest_source=None;self.aligning=False
        self.tzoom=1.;self.tleft=0.;self.tvy=0;self._max_vy=0;self._ime_on=None;self._ime_ok=None;self._ime_targets=()
        self.message=tk.StringVar(value="Thêm video hoặc chuyển giọng từ tab Lồng tiếng CapCut.")
        self.pen=False;self._pen_pts=None;self.pen_color=tk.StringVar(value="Đỏ");self.pen_lw=tk.StringVar(value="0.8")
        self.res=tk.StringVar(value=self.p["size"])
        self.fps=tk.StringVar(value="30")
        self.scale=tk.DoubleVar(value=0)
        self.fields={n:tk.StringVar() for n in ("text","font","look","start","end","speed","gain","semitones","voice_fx","voice_eff","size","opacity","rot","strength","bg_round","anim_in","anim_loop","anim_out","anim_di","anim_do","zoom","ox","oy")+ADJ_FIELDS+SHP_FIELDS}
        self.pitch=tk.BooleanVar()
        self.xform_all=tk.BooleanVar(value=True)         # keo / thu phong mot clip Video thi ap cho moi clip (hoac cho ca cum quet chon)
        T.setup_style(self)
        style=ttk.Style(self)
        style.configure("Edit.Horizontal.TScale",background=MINT,troughcolor=INPUT,bordercolor=BORDER,lightcolor=MINT,darkcolor=MINT,gripcount=0)
        style.map("Edit.Horizontal.TScale",background=[("active",MINT)])
        style.configure("Edit.Horizontal.TProgressbar",troughcolor=INPUT,background=MINT,lightcolor=MINT,darkcolor=MINT,bordercolor=BORDER,thickness=14)
        # Khung xem la thu quan trong nhat: tieu de + mo ta chung mot dong, lề gon, bot rong thu vien / thuoc tinh de khung xem to hon.
        self.lib_w,self.insp_w=(320,284) if self.winfo_screenheight()<900 else (380,310)      # kho tu lieu rong hon (thanh tab ngang + cot nhom kieu CapCut)
        # Thanh tren kieu CapCut PC: [Edit] Tep · Bo cuc · Ban dung tam · ✨ Tu dung ...... ten dong thoi gian ...... khung · ⌨ · Xuat
        bar=tk.Frame(self,bg=PANEL);bar.pack(fill="x",padx=0,pady=(0,4))
        head=tk.Frame(bar,bg=PANEL);head.pack(fill="x",padx=10,pady=5)
        sep=lambda:tk.Frame(head,bg=BORDER,width=1).pack(side="left",fill="y",padx=7,pady=4)
        tk.Label(head,text="Edit",font=T.FONTB,bg=PANEL,fg=WHITE,anchor="w").pack(side="left",padx=(2,8))
        T.Btn(head,"Xuất",self.export,kind="cyan",padx=14,pady=5,font=T.FONTB,icon="export").pack(side="right",padx=(2,0))
        T.IconBtn(head,"tools",self.open_keys,tip="Phím tắt",kind="flat",size=30).pack(side="right",padx=2)
        self.frame_info=tk.Label(head,bg=PANEL,fg=MUTED,font=FONTS);self.frame_info.pack(side="right",padx=(4,8))
        self._menu(head,"Tệp",[("Bản dựng mới (xóa hết)…",self.clear_project),("Mở bản dựng…",self.load),("Lưu bản dựng…",self.save),("Khung hình và FPS…",self.canvas_settings),("Âm lượng video…",self.open_mixer),("Nhập SRT / TXT…",self.add_srt),("Xuất phụ đề SRT / TXT…",self.export_subs),("Tìm và thay…",self.find_replace),("Dịch phụ đề…",self.translate_subs),("Dịch song ngữ…",lambda:self.translate_subs(both=True)),("⌨ Phím tắt…",self.open_keys)]).pack(side="left",padx=2)
        self._menu(head,"Bố cục",[("Ẩn/hiện thư viện",lambda:self.toggle_side("media")),("Ẩn/hiện thuộc tính",lambda:self.toggle_side("inspector")),("Khung xem lớn",self.focus_layout),("Chụp riêng được hình video (bật / tắt)",self.toggle_own_player),("Khôi phục bố cục",self.reset_layout)]).pack(side="left",padx=2)
        self._menu(head,"Bản dựng tạm",icon="delete",items=[("Xóa bản dựng đang mở (sau khi xuất xong)…",self.delete_open_work),("Chọn bản dựng khác để xóa…",self.delete_other_work)]).pack(side="left",padx=2)
        sep()
        self.auto_button=T.Btn(head,"Tự dựng",self.auto_build,kind="tog_on",padx=12,pady=5,font=T.FONTB,icon="sparkles");self.auto_button.pack(side="left",padx=2)      # giong TTS + video goc -> ban dung hoan chinh (edit_autoedit)
        self.saved_lb=tk.Label(head,text="",bg=PANEL,fg=MUTED,font=FONTS);self.saved_lb.pack(side="left",padx=(8,0))      # «Đã tự lưu 15:03:25» (kieu CatCut)
        self.projects=edit_projects.Projects()
        self.proj_bar=edit_projects.Bar(head,self,dict(PANEL=PANEL,PANEL2=PANEL2,TEXT=WHITE,MUTED=MUTED,ACCENT=MINT,FONTB=FONTB,FONTS=FONTS))
        self.proj_bar.pack(side="left",expand=True)          # tab du an giua thanh tren: ＋ Dự án mới ngay canh, ✕ xoa du an
        self.tl_title=tk.Label(head,text="",bg=PANEL,fg=MUTED,font=FONTS)          # ten dong thoi gian (hien o thanh tab timeline)
        self.stop_btn=self._button(head,"Dừng xuất",self.stop);self.stop_btn.configure(state="disabled")
        # Cac nut viec (Dò sub / Tự căn audio...) nam o thanh danh muc ben trai (make_workarea), tao truoc de cac phan khac dung chung
        self._cat_pending=[]
        self.ocrbar=tk.Frame(self,bg=PANEL,highlightbackground=BORDER,highlightthickness=1)
        tk.Label(self.ocrbar,text="Đề xuất che mờ",bg=PANEL,fg=MINT,font=FONTB,padx=9,pady=3).pack(side="left")
        self.accept_button=self._button(self.ocrbar,"Áp dụng",self.accept_suggestions);self.accept_button.pack(side="left",padx=2)
        self.drop_button=self._button(self.ocrbar,"Bỏ",self.drop_suggestions);self.drop_button.pack(side="left",padx=2)
        self.penbar=tk.Frame(self,bg=PANEL,highlightbackground=BORDER,highlightthickness=1)          # thanh but ve tay: hien khi bam «Vẽ tay…»
        tk.Label(self.penbar,text="✎ Vẽ tay: kéo chuột trên khung xem",bg=PANEL,fg=MINT,font=FONTB,padx=9,pady=3).pack(side="left")
        tk.Label(self.penbar,text="Màu",bg=PANEL,fg=MUTED,font=FONTS).pack(side="left",padx=(8,2))
        self.pen_combo=ttk.Combobox(self.penbar,textvariable=self.pen_color,values=edit_shapes.COLOR_NAMES[1:],width=11,state="normal");self.pen_combo.pack(side="left")
        tk.Label(self.penbar,text="Nét dày (%)",bg=PANEL,fg=MUTED,font=FONTS).pack(side="left",padx=(10,2))
        self.pen_slider=edit_slider.GlossSlider(self.penbar,self.pen_lw,.2,6,step=.1,fmt="%g",default=.8,width=130);self.pen_slider.pack(side="left",padx=(0,8))
        self._button(self.penbar,"Xong",self.stop_pen,accent=True).pack(side="left",padx=2)
        tk.Label(self,textvariable=self.message,bg=BG,fg=MUTED,font=FONTS,anchor="w",justify="left").pack(side="bottom",fill="x",padx=12,pady=(2,4))
        self.bar=tk.Frame(self,bg=PANEL,highlightbackground=BORDER,highlightthickness=1)      # thanh tien trinh: hien khi xuat video / tu can / phu de tu dong
        self.bar_title=tk.Label(self.bar,text="",bg=PANEL,fg=WHITE,font=FONTB,padx=10,pady=5,anchor="w");self.bar_title.pack(side="left")
        self.bar_info=tk.Label(self.bar,text="",bg=PANEL,fg=MINT,font=FONTB,padx=10,anchor="e",width=32);self.bar_info.pack(side="right")
        self.bar_pb=T.GradBar(self.bar,height=14,shine=True);self.bar_pb.pack(side="left",fill="x",expand=True,pady=7)           # bo tron, chuyen mau ngoc -> xanh troi -> tim
        self.bar_t0=None
        self.dock=tk.PanedWindow(self,orient=tk.VERTICAL,bd=0,bg=BG,sashwidth=8,sashrelief="flat",opaqueresize=True)
        self.dock.pack(fill="both",expand=True,padx=10,pady=(1,1))
        self.make_workarea()
        timeline_bay=self.timeline_bay=tk.Frame(self.dock,bg=PANEL,highlightbackground=FRAME,highlightthickness=1)
        tall=self.winfo_screenheight()>=900                       # man cao: timeline cao hon de thay ro hinh / song am
        sh=self.winfo_screenheight()
        self.bay_h=405 if sh>=1000 else 340 if tall else 230                            # hang tab dong thoi gian chi hien khi co tu 2 ban dung
        self.dock.add(timeline_bay,height=self.bay_h,minsize=200,stretch="never")
        self.tl_strip=edit_tabs.Strip(timeline_bay,self);self.tl_strip.pack(fill="x",pady=(2,0),padx=2);self._tl_draw()
        scr=tk.Frame(timeline_bay,bg=PANEL);scr.pack(fill="x",pady=(1,0));self.tl_strip.anchor=scr
        # Thanh cong cu timeline kieu CapCut: chi bieu tuong phang. Trai: chon / cat, hoan tac, tach, xoa trai / phai, xoa, danh dau, cat khung, lat, dong bang, phu de, «⋯».
        def ib(parent,icon,cmd,action,label,side="left",**kw):
            b=T.IconBtn(parent,icon,cmd,tip=self._tip(action,label),kind="flat",size=26);b.pack(side=side,**kw)
            if action:self._key_tips[action]=(b,icon,label)
            return b
        def bar_sep(side="left"):tk.Frame(scr,bg=BORDER,width=1).pack(side=side,fill="y",padx=5,pady=5)
        self.tool="select";self.tool_btns={}
        self.tool_btns["select"]=ib(scr,"select",lambda:self.set_tool("select"),"tool_select","Chọn")
        self.tool_btns["blade"]=ib(scr,"blade",lambda:self.set_tool("blade"),"tool_blade","Cắt bằng chuột: bấm vào đâu cắt ở đó")
        ib(scr,"undo",self.do_undo,"undo","Hoàn tác",padx=(6,0))
        ib(scr,"redo",self.do_redo,"redo","Làm lại")
        bar_sep()
        for icon,mode,action,label in (("cutl","head","cut_head","Cắt trái: bỏ phần đầu đến vạch"),("split","split","split","Cắt đôi tại vạch"),("cutr","tail","cut_tail","Cắt phải: bỏ phần cuối từ vạch")):          # thu tu nhu CapCut: trai · doi · phai
            ib(scr,icon,lambda m=mode:self.cut_at_playhead(m),action,label)
        ib(scr,"delete",self.remove,"delete","Xóa lớp / đoạn đang chọn")
        mark=ib(scr,"marker",self.toggle_mark,"mark","Đánh dấu / bỏ dấu tại vạch phát (chuột phải: tự dò nhịp nhạc)")
        if mark is not None:mark.bind("<Button-3>",lambda e:self.beat_menu(e.widget),add="+")
        ib(scr,"crop",lambda:self.crop_dialog(),None,"Cắt khung")
        ib(scr,"flip",self.flip_clip,"flip","Lật ngang clip (soi gương)")
        ib(scr,"freeze",lambda:self.freeze_frame(),None,"Đóng băng khung hình")
        ib(scr,"cc",lambda:self.auto_subs(),None,"Phụ đề tự động")
        self.clip_tool_btn=ib(scr,"more",lambda:self.clip_tool_menu(self.clip_tool_btn),None,"Công cụ khác: tách tiếng, tách giọng, phát ngược, tốc độ…")
        self._paint_tool()
        # Phai: ghi am, ba cong tac hut / lien ket, thuoc, thu phong.
        self.tc=tk.Label(scr,bg=PANEL,fg=MUTED,font=FONTS,width=5,anchor="e");self.tc.pack(side="right",padx=(2,4))
        ib(scr,"zoomin",lambda:self.zoom_timeline(ZOOM_STEP),"zoom_in","Giãn timeline",side="right")
        self.zoomvar=tk.DoubleVar(value=0.)
        self.zoomscale=SeekBar(scr,from_=0,to=1,variable=self.zoomvar,command=self._zoom_slider,length=84,height=14,thin=True)
        self.zoomscale.pack(side="right",padx=2)
        ib(scr,"zoomout",lambda:self.zoom_timeline(1/ZOOM_STEP),"zoom_out","Thu timeline",side="right")
        views=[("Xem ~10 giây quanh vạch",lambda:self.zoom_span(10.)),("Xem ~30 giây quanh vạch",lambda:self.zoom_span(30.)),("Xem ~2 phút quanh vạch",lambda:self.zoom_span(120.)),
               ("Dịch trái",lambda:self.pan_timeline(-.55)),("Dịch phải",lambda:self.pan_timeline(.55)),("Vừa timeline",self.reset_timeline),("Nhìn rộng (25%)",self.overview_timeline)]
        def view_menu():
            m=self._new_menu()
            for n_,a_ in views:m.add_command(label=n_,command=a_)
            self._popup(m,ruler_btn)
        ruler_btn=ib(scr,"ruler",view_menu,None,"Thước: xem vừa timeline / 10 giây / 30 giây…",side="right")
        bar_sep("right")
        self.snap_auto=True;self.snap_main=True;self.snap_link=True;self.snap_btns={}
        for key,icon,act,label in (("link","link","link","Liên kết"),("main","main","snap_main","Hút đoạn chính"),("auto","snap","snap_auto","Tự động gắn")):
            self.snap_btns[key]=ib(scr,icon,lambda k=key:self.toggle_snap(k),act,label,side="right")
        self._paint_snap()
        bar_sep("right")
        ib(scr,"mic",self.record_voice,None,"Ghi âm giọng",side="right")
        try:self._ruler_px=max(TLm.RULER, font.Font(root=self,font=FONTS).metrics("linespace")+9)
        except (tk.TclError,TypeError):self._ruler_px=TLm.RULER
        self.timeline=tk.Canvas(timeline_bay,bg=PANEL,height=max(192,TLm.min_height(ruler=self._ruler_px)) if tall else 170,highlightthickness=0,takefocus=True)
        self.timeline.pack(fill="both",expand=True)
        # Bind only the timeline, never a font/text field.
        self.bind_all("<FocusIn>",self._queue_ime_sync,add="+")
        if IME_AWARE:self.bind_all("<Activate>",self._queue_ime_sync,add="+")  # e.g. returning to windowed Edit with Alt+Tab
        self.bind("<Unmap>",self._queue_ime_sync,add="+")
        self.bind_all("<KeyPress>",self._global_key,add="+")          # Z / X (hoac + / −) phong / thu timeline o BAT KY dau trong trang Edit, tru khi dang go chu
        self.timeline.bind("<Control-MouseWheel>",self._wheel_zoom)
        self.timeline.bind("<Control-Button-4>",lambda e:self._wheel_zoom(e,1))
        self.timeline.bind("<Control-Button-5>",lambda e:self._wheel_zoom(e,-1))
        for canvas in (self.preview,self.timeline):
            # Moi phim tat (S / Q / W / F / Delete / Ctrl+Z / phim cach / Ctrl+C...) di qua MOT cho: _global_key tra bang phim (edit_keys) -> gan lai duoc
            canvas.bind("<KeyPress>",self._global_key)                                              # chac an: bam trong khung xem / timeline thi Z / X dung o day, khong phu thuoc bind_all
            canvas.bind("<Button-3>",self._context_menu)                                            # chuot phai: menu kem phim tat dang gan
            if sys.platform=="darwin":canvas.bind("<Button-2>",self._context_menu)
        self.timeline.bind("<Escape>",self._clear_group)
        self.timeline.bind("<MouseWheel>",lambda e:self.scroll_tracks(-1 if e.delta>0 else 1))          # lan chuot: cuon cac hang len / xuong (nhu CapCut); Ctrl + lan: phong / thu; Shift + lan chi de tam cho bang cam ung ngang (khong ghi trong huong dan)
        self.timeline.bind("<Button-4>",lambda e:self.scroll_tracks(-1))
        self.timeline.bind("<Button-5>",lambda e:self.scroll_tracks(1))
        self.timeline.bind("<Shift-MouseWheel>",lambda e:self.pan_timeline(-.2 if e.delta>0 else .2))
        self.timeline.bind("<Shift-Button-4>",lambda e:self.pan_timeline(-.2))
        self.timeline.bind("<Shift-Button-5>",lambda e:self.pan_timeline(.2))
        for event,callback in (("<Configure>",lambda e:self.draw_timeline()),("<ButtonPress-1>",self.t_press),("<B1-Motion>",self.t_motion),("<ButtonRelease-1>",self.release),("<Motion>",self.t_hover)):
            self.timeline.bind(event,callback)
        self._sync_ratio()
        self.inspect()
        self.clock()
        self._auto_ready=False;self._auto_sig=None;self._restored=False
        self.after(150,self._autosave_start)                                           # nap lai ban dung lan truoc (neu co) roi tu luu moi 8 giay
        # bo goc cac khung lon cho dong bo (kieu CapCut)
        T.round_corners(self.media,PANEL,BG,FRAME)
        T.round_corners(self.writer,(PANEL2,PANEL2,PANEL,PANEL),BG,FRAME)          # dau khung xem la thanh «Trinh phat» nen dam hon
        T.round_corners(self.inspector,PANEL,BG,FRAME)
        T.round_corners(self.timeline_bay,PANEL,BG,FRAME)
        for bar_ in (self.bar,self.ocrbar,self.penbar):T.round_corners(bar_,PANEL,BG,BORDER,8)
        for frame_,inside_,outside_,r_ in self.__dict__.pop("_round_later",()):T.round_corners(frame_,inside_,outside_,FRAME,r_)
    def _button(self,parent,label,action,accent=False):
        return T.Btn(parent,label,action,kind="cyan" if accent else "soft",padx=12 if accent else 10,pady=5,font=T.FONTB)
    def _popup(self,menu,button):
        try:menu.tk_popup(button.winfo_rootx(),button.winfo_rooty()+button.winfo_height()+2)
        finally:menu.grab_release()
    def _new_menu(self):
        return tk.Menu(self,tearoff=False,bg=T.PANEL2,fg=T.TEXT,activebackground=T.mix(PANEL2,"#ffffff",.14),activeforeground="#ffffff",relief="flat",bd=0,font=T.FONT)
    def _icon_label(self,parent,name,bg=None,size=14,fallback=""):
        """Nhan chi co bieu tuong (o tim...)."""
        bg=bg or PANEL2
        try:
            im=edit_icons.photo(parent,name,size,MUTED)
            w=tk.Label(parent,image=im,bg=bg);w.image=im
            return w
        except Exception:
            return tk.Label(parent,text=fallback,bg=bg,fg=MUTED,font=(UI,10))
    def _menu(self,parent,label,items,icon=None):
        m=self._new_menu()
        for n,action in items:
            if isinstance(action,(list,tuple)):                       # muc con: (ten, [(ten con, ham), ...])
                sub=self._new_menu()
                for sn,sa in action:sub.add_command(label=sn,command=sa)
                m.add_cascade(label=n,menu=sub)
            else:m.add_command(label=n,command=action)
        w=T.Btn(parent,label+"  ▾" if label else "",None,kind="soft",padx=11 if label else 7,pady=5,font=FONTB,icon=icon)
        w.configure(command=lambda:self._popup(m,w))
        return w
    def toggle_side(self,which):
        item=self.media if which=="media" else self.inspector
        if str(item) in tuple(map(str,self.sides.panes())):
            self.sides.forget(item)
        elif which=="media":
            self.sides.add(item,minsize=120,width=self.lib_w,stretch="never",before=self.writer)
        else:
            self.sides.add(item,minsize=240,width=self.insp_w,stretch="never",after=self.writer)
    def focus_layout(self):
        for item in (self.media,self.inspector):
            if str(item) in tuple(map(str,self.sides.panes())):self.sides.forget(item)
    def reset_layout(self):
        if str(self.media) not in tuple(map(str,self.sides.panes())):self.toggle_side("media")
        if str(self.inspector) not in tuple(map(str,self.sides.panes())):self.toggle_side("inspector")
        self.update_idletasks()
        self.dock.sash_place(0,0,max(120,self.dock.winfo_height()-self.bay_h))
        total=self.sides.winfo_width()
        if total>700:
            self.sides.sash_place(0,self.lib_w,0)
            self.sides.sash_place(1,max(470,total-self.insp_w-8),0)
    def canvas_settings(self):
        w=tk.Toplevel(self);w.title("Khung hình và FPS");w.transient(self.winfo_toplevel());w.configure(bg=BG)
        a=tk.StringVar(w,self.p["size"]);b=tk.StringVar(w,str(self.p["fps"]))
        for label,var,values in (("Độ phân giải",a,list(core.SIZES)),("Tốc độ khung hình",b,[24,25,30,60])):
            row=tk.Frame(w,bg=BG);row.pack(fill="x",padx=14,pady=7)
            tk.Label(row,text=label,width=18,anchor="w",bg=BG,fg=WHITE,font=FONT).pack(side="left")
            ttk.Combobox(row,textvariable=var,values=values,state="readonly",width=18).pack(side="right")
        c=tk.StringVar(w,str(self.jump_frames_now()))
        row=tk.Frame(w,bg=BG);row.pack(fill="x",padx=14,pady=7)
        tk.Label(row,text="Mũi tên ← / → nhảy",width=18,anchor="w",bg=BG,fg=WHITE,font=FONT).pack(side="left")
        tk.Label(row,text="khung",bg=BG,fg=MUTED,font=FONTS).pack(side="right")
        ttk.Spinbox(row,textvariable=c,from_=1,to=self.JUMP_MAX,width=8).pack(side="right",padx=(0,6))
        def apply():
            self.res.set(a.get());self.fps.set(b.get());self.set_canvas()
            try:self.set_jump_frames(int(float(str(c.get()).replace(",","."))))
            except ValueError:pass
            w.destroy()
        self._button(w,"Áp dụng",apply,accent=True).pack(side="right",padx=14,pady=(4,12))
        edit_ask.place_over_app(w,self)
    CATS=(("media","▣","Tư liệu"),("tpl","▤","Mẫu"),("audio","♪","Âm thanh"),("text","T","Văn bản"),("sticker","☆","Nhãn dán"),("vfx","✦","Hiệu ứng"),("tr","⋈","Chuyển cảnh"),("flt","◐","Bộ lọc"),("caps","☰","Chú thích"),("adjust","☼","Điều chỉnh"),("tools","⌨","Phím tắt"))
    LOOK_CATS=("vfx","tr","flt")
    PAGE_ICONS={("audio","add"):"music",("audio","rec"):"mic",("audio","bgm"):"wave",("audio","pieces"):"import",("audio","align"):"sparkles",("audio","mix"):"adjust",("audio","sfx"):"volume",("audio","beat"):"marker",
                ("text","add"):"text",("text","srt"):"download",("text","srtout"):"export",("text","auto"):"cc",("text","find"):"search",("text","translate"):"translate",("text","scan"):"scan",("text","blur"):"layers",
                ("caps","auto"):"cc",("caps","srt"):"download",("caps","out"):"export",("caps","tr"):"translate",("caps","find"):"search",("caps","read"):"volume",
                ("caps","bi"):"translate",("caps","readorig"):"volume",("caps","droporig"):"delete",("caps","droptl"):"delete",("text","bi"):"translate",
                ("sticker","open"):"sticker",("sticker","pen"):"pen",("sticker","blur"):"blur",("sticker","flip"):"flip"}
    def _make_categories(self):
        """Hang tab NGANG tren dau kho tu lieu kieu CapCut: bieu tuong o tren, ten o duoi (Tu lieu · Am thanh · Van ban · Nhan dan · Hieu ung · Chuyen canh · Bo loc · Chu thich
        · Dieu chinh · Phim tat). Kho hep hon hang tab thi co mui ten ‹ › va lan chuot de cuon; tab dang mo tu cuon vao tam nhin. Hieu ung / Chuyen canh / Bo loc: cot nhom + o tim + luoi mau."""
        bar=tk.Frame(self.media,bg=PANEL);bar.pack(side="top",fill="x")
        cv=self.cat_canvas=tk.Canvas(bar,bg=PANEL,highlightthickness=0,bd=0,width=10,height=44,xscrollincrement=1);cv.pack(fill="x",expand=True)
        strip=self.cat_strip=tk.Frame(cv,bg=PANEL);cv.create_window(0,0,window=strip,anchor="nw")
        arrows={d:tk.Label(bar,text=t,bg=PANEL2,fg=WHITE,font=(UI,13,"bold"),padx=3,cursor="hand2") for d,t in ((-1,"‹"),(1,"›"))}
        def marks(*_):
            lo,hi=cv.xview()
            for d,lb in arrows.items():
                if (lo>.001 if d<0 else hi<.999):lb.place(relx=0 if d<0 else 1,rely=0,relheight=1,anchor="nw" if d<0 else "ne");lb.lift()
                else:lb.place_forget()
        def fit(_e=None):
            need,h=strip.winfo_reqwidth(),strip.winfo_reqheight()
            cv.configure(height=h,scrollregion=(0,0,max(need,cv.winfo_width()),h))
            marks()
        def slide(d):
            cv.xview_scroll(int(d),"units");marks()
        def wheel(e):
            if strip.winfo_reqwidth()>cv.winfo_width():slide(-48 if (getattr(e,"delta",0)>0 or getattr(e,"num",0)==4) else 48)
            return "break"
        for d,lb in arrows.items():lb.bind("<Button-1>",lambda e,d=d:slide(d*max(60,cv.winfo_width()-80)))
        held={}
        def grab(e):held.update(x=e.x_root,left=cv.canvasx(0),moved=False)
        def pull(e):                                  # giu chuot keo ngang de cuon hang tab (keo thi khong tinh la bam chon tab)
            need=strip.winfo_reqwidth()
            if "x" not in held or need<=cv.winfo_width():return
            dx=e.x_root-held["x"]
            if not held["moved"] and abs(dx)<6:return
            held["moved"]=True
            if getattr(e.widget,"_down",False):e.widget._down=False;e.widget._draw()
            cv.xview_moveto(max(0,held["left"]-dx)/need);marks()
        def draggable(w):w.bind("<ButtonPress-1>",grab,add="+");w.bind("<B1-Motion>",pull,add="+")
        draggable(cv)
        strip.bind("<Configure>",fit);cv.bind("<Configure>",fit)
        for ev in ("<MouseWheel>","<Button-4>","<Button-5>"):cv.bind(ev,wheel)
        def reveal(key):
            b=self.cat_btns.get(key)
            if b is None:return
            need,have=max(strip.winfo_reqwidth(),1),cv.winfo_width()
            if have<=1 or need<=have:return
            x0,x1=b.winfo_x(),b.winfo_x()+b.winfo_width();left=cv.xview()[0]*need
            if x0<left+18:cv.xview_moveto(max(0,x0-18)/need)
            elif x1>left+have-18:cv.xview_moveto(min(need-have,x1-have+18)/need)
            marks()
        self._reveal_cat=reveal
        tk.Frame(self.media,bg=BORDER,height=1).pack(side="top",fill="x")
        self.cat_btns={};self.cat_pages={}
        body=tk.Frame(self.media,bg=PANEL);body.pack(side="top",fill="both",expand=True)
        for key,_glyph,label in self.CATS:
            b=T.TabBtn(strip,key,label,lambda k=key:self.show_cat(k),font=(UI,8));b.pack(side="left")
            for ev in ("<MouseWheel>","<Button-4>","<Button-5>"):b.bind(ev,wheel)
            draggable(b)
            self.cat_btns[key]=b
            if key not in self.LOOK_CATS:self.cat_pages[key]=tk.Frame(body,bg=PANEL)
        self.cat_pages["looks"]=tk.Frame(body,bg=PANEL)
        def page(key,title,items):
            pg=self.cat_pages[key]
            tk.Label(pg,text=title,font=CAPTION,anchor="w",bg=PANEL,fg=MUTED).pack(fill="x",padx=12,pady=(10,4))
            made={};gr=tk.Frame(pg,bg=PANEL);gr.pack(fill="x",padx=8)          # nut viec xep 2 cot (gon, con cho cho luoi mau)
            for k,(label,fn,tag) in enumerate(items):
                w=T.Btn(gr,label,fn,kind="tog",padx=4,pady=6,font=FONTS,icon="shapes" if tag.startswith("s_") else self.PAGE_ICONS.get((key,tag)))
                w.grid(row=k//2,column=k%2,padx=2,pady=2,sticky="ew");made[tag]=w
            for c_ in range(2):gr.columnconfigure(c_,weight=1)
            return made
        a=page("audio","Âm thanh",(("Thêm âm thanh",self.add_audio,"add"),("Ghi âm giọng",self.record_voice,"rec"),("Nhạc nền",self.add_bgm,"bgm"),
                                    ("Giọng từng câu",self.import_pieces,"pieces"),("Tự căn audio",self.auto_align,"align"),("Âm lượng",self.open_mixer,"mix"),("Hiệu ứng âm",lambda:self.sfx_menu(self.sfx_button),"sfx"),("Dò nhịp nhạc",lambda:self.beat_menu(self.beat_button),"beat")))
        self.align_button=a["align"];self.sfx_button=a["sfx"];self.beat_button=a["beat"]
        t=page("text","Chữ và phụ đề",(("Thêm văn bản",self.add_text,"add"),("Nhập SRT / TXT",self.add_srt,"srt"),("Xuất SRT / TXT",self.export_subs,"srtout"),("Phụ đề tự động",self.auto_subs,"auto"),("Tìm và thay",self.find_replace,"find"),("Dịch phụ đề",self.translate_subs,"translate"),
                                       ("Dịch song ngữ",lambda:self.translate_subs(both=True),"bi"),("Dò sub cũ",self.scan_subs,"scan"),("Sub lên vùng mờ",self.subs_on_blur,"blur")))
        self.scan_button=t["scan"]
        page("caps","Chú thích, phụ đề",(("Phụ đề tự động",self.auto_subs,"auto"),("Nhập SRT / TXT",self.add_srt,"srt"),("Xuất SRT / TXT",self.export_subs,"out"),
                                         ("Dịch phụ đề",self.translate_subs,"tr"),("Tìm và thay",self.find_replace,"find"),("Đọc tất cả",lambda:self.read_text_layers("all"),"read"),
                                         ("Dịch song ngữ",lambda:self.translate_subs(both=True),"bi"),("Đọc hàng gốc",lambda:self.read_text_layers("orig"),"readorig"),
                                         ("Xóa hàng gốc",lambda:self.drop_sub_row(False),"droporig"),("Xóa hàng dịch",lambda:self.drop_sub_row(True),"droptl")))
        apg=self.cat_pages["adjust"]
        tk.Label(apg,text="Điều chỉnh nhanh: bấm để áp cho clip",font=CAPTION,anchor="w",bg=PANEL,fg=MUTED).pack(fill="x",padx=12,pady=(10,4))
        ag=tk.Frame(apg,bg=PANEL);ag.pack(fill="x",padx=10)
        for k,(name,vals) in enumerate(self.ADJ_PRESETS):
            cell=tk.Label(ag,text=name,bg=PANEL2,fg=WHITE,font=(UI,8),height=2,cursor="hand2",highlightthickness=1,highlightbackground=FRAME)
            cell.grid(row=k//3,column=k%3,padx=2,pady=2,sticky="nsew");cell.bind("<Button-1>",lambda e,v=vals,n=name:self.apply_adj_preset(n,v))
        for c_ in range(3):ag.columnconfigure(c_,weight=1)
        T.Btn(apg,"Mở bảng Điều chỉnh của clip",lambda:(self.show_clip_tab("adjust")),kind="tog",padx=8,pady=5,font=FONTS,icon="adjust").pack(fill="x",padx=12,pady=(8,2))
        import edit_catalog
        tpg=self.cat_pages["text"]
        tk.Label(tpg,text="Mẫu văn bản",font=CAPTION,anchor="w",bg=PANEL,fg=MUTED).pack(fill="x",padx=12,pady=(10,4))
        tg=tk.Frame(tpg,bg=PANEL);tg.pack(fill="x",padx=10)
        for k,tpl in enumerate(edit_catalog.TEXT_TEMPLATES):
            cell=tk.Label(tg,text=tpl["name"],bg=PANEL2,fg=WHITE,font=(UI,8,"bold"),height=2,cursor="hand2",highlightthickness=1,highlightbackground=FRAME,wraplength=90)
            cell.grid(row=k//3,column=k%3,padx=2,pady=2,sticky="nsew");cell.bind("<Button-1>",lambda e,t=tpl:self.add_text_template(t))
            fx=tpl.get("txs",{})
            try:cell.configure(fg=fx.get("glow") or fx.get("fill") or WHITE,bg=fx.get("bg") or PANEL2)
            except tk.TclError:pass
        for c_ in range(3):tg.columnconfigure(c_,weight=1)
        page("sticker","Nhãn dán và hình vẽ",(("Kho nhãn dán",self.open_stickers,"open"),("Vẽ tay",self.start_pen,"pen"))
             +tuple((n,lambda t=t:self.add_shape(t),"s_"+t) for n,t in edit_shapes.SHAPES[:6])
             +(("Vùng che mờ",self.add_blur,"blur"),("Lật cả video",self.flip_all_video,"flip")))
        self._make_look_picker(self.cat_pages["looks"])
        self.templates=edit_templates_ui.TemplatePanel(self,self.cat_pages["tpl"])
        tk.Label(self.cat_pages["tools"],text="Phím tắt",font=CAPTION,anchor="w",bg=PANEL,fg=MUTED).pack(fill="x",padx=12,pady=(10,4))
        T.Btn(self.cat_pages["tools"],"Gán lại phím tắt…",self.open_keys,kind="tog",padx=10,pady=6,font=T.FONTB,icon="tools").pack(fill="x",padx=10,pady=2)
    LOOK_KINDS=(("flt","Bộ lọc"),("vfx","Hiệu ứng"),("tr","Chuyển cảnh"))
    def _look_names(self,kind):
        return {"flt":edit_adjust.FILTER_NAMES,"vfx":edit_vfx.NAMES,"tr":edit_vfx.TRANS_NAMES}[kind]
    def _make_look_picker(self,parent):
        """Luoi bo loc / hieu ung video / chuyen canh kieu CapCut: o tim (bo dau) tren cung, cot nhom ben trai (★ Yeu thich, Tat ca, Thinh hanh...),
        luoi o co hinh mau ben phai; bam o la ap cho clip dang chon, chuot phai = them / bo yeu thich."""
        import edit_catalog
        box=tk.Frame(parent,bg=PANEL);box.pack(fill="both",expand=True,padx=6,pady=(8,0))
        self.look_tabs={};self.look_kind="flt";self.look_group={k:edit_catalog.ALL for k in self.LOOK_CATS};self.look_query=tk.StringVar(self,value="")
        srow=tk.Frame(box,bg=PANEL2,highlightthickness=1,highlightbackground=FRAME);srow.pack(fill="x",pady=(0,6))
        self._icon_label(srow,"search",fallback="⌕").pack(side="left",padx=(6,4))
        self.look_search=tk.Entry(srow,textvariable=self.look_query,bg=PANEL2,fg=WHITE,insertbackground=WHITE,relief="flat",bd=0,font=FONTS)
        self.look_search.pack(side="left",fill="x",expand=True,ipady=3)
        self.look_query.trace_add("write",lambda *a:self.after_idle(lambda:self.show_looks(self.look_kind,keep=True)))
        self.look_count=tk.Label(box,text="",bg=PANEL,fg=MUTED,font=(UI,8),anchor="w");self.look_count.pack(fill="x")
        mid=tk.Frame(box,bg=PANEL);mid.pack(fill="both",expand=True)
        self.look_side=tk.Frame(mid,bg=PANEL,width=78);self.look_side.pack(side="left",fill="y");self.look_side.pack_propagate(False)
        lf=tk.Frame(mid,bg=PANEL);lf.pack(side="left",fill="both",expand=True)
        cv=tk.Canvas(lf,bg=PANEL,highlightthickness=0,bd=0,height=300)          # luoi o co hinh mau (kieu CapCut), cuon doc
        sc=T.RoundScroll(lf,command=cv.yview);cv.configure(yscrollcommand=sc.set)
        sc.pack(side="right",fill="y");cv.pack(side="left",fill="both",expand=True)
        self.look_grid=tk.Frame(cv,bg=PANEL);win=cv.create_window(0,0,window=self.look_grid,anchor="nw")
        self.look_grid.bind("<Configure>",lambda e:cv.configure(scrollregion=cv.bbox("all")))
        cv.bind("<Configure>",lambda e:cv.itemconfigure(win,width=e.width))
        def wheel(e):
            cv.yview_scroll(-1 if (getattr(e,"delta",0)>0 or getattr(e,"num",0)==4) else 1,"units");return "break"
        for w_ in (cv,self.look_grid):
            for ev in ("<MouseWheel>","<Button-4>","<Button-5>"):w_.bind(ev,wheel)
        self._look_wheel=wheel;self.look_canvas=cv;self.look_cells={}
        edit_dragscroll.area(cv)
        self.show_looks("flt")
    def _look_sidebar(self,kind):
        import edit_catalog
        for w_ in self.look_side.winfo_children():w_.destroy()
        cur=self.look_group.get(kind,edit_catalog.ALL);favs=edit_catalog.load_favs().get(kind,[])
        for g in edit_catalog.categories(kind):
            on=g==cur
            txt=g+("  %d"%len(favs) if g==edit_catalog.FAV and favs else "")
            lb=tk.Label(self.look_side,text=txt,bg=PANEL2 if on else PANEL,fg=WHITE if on else MUTED,font=FONTS,anchor="w",padx=6,pady=4,cursor="hand2",wraplength=72,justify="left")
            lb.pack(fill="x",pady=1);lb.bind("<Button-1>",lambda e,g=g:self._look_set_group(kind,g))
    def _look_set_group(self,kind,group):
        self.look_group[kind]=group;self.show_looks(kind)
    def _look_fav(self,kind,name):
        import edit_catalog
        on=edit_catalog.toggle_fav(kind,name)
        self.say(("Đã thêm «%s» vào Yêu thích." if on else "Đã bỏ «%s» khỏi Yêu thích.")%name)
        self.show_looks(kind,keep=True)
    def show_looks(self,kind,keep=False):
        import edit_catalog
        if kind!=self.__dict__.get("look_kind") and not keep and self.__dict__.get("look_query") is not None and self.look_query.get():
            self.look_query.set("")
        self.look_kind=kind
        grid=self.__dict__.get("look_grid")
        if grid is None:return
        self._look_sidebar(kind)
        self._tile_stop()
        for w_ in grid.winfo_children():w_.destroy()
        self.look_cells={}
        favs=edit_catalog.load_favs().get(kind,[])
        names=edit_catalog.names(kind,self._look_names(kind),self.look_group.get(kind,edit_catalog.ALL),self.look_query.get(),favs)
        for i,n in enumerate(names):
            lab="⊘ Bỏ" if n=="Không" else (("★ " if n in favs else "")+n)
            cell=tk.Label(grid,text=lab,bg=PANEL2,fg=WHITE,font=(UI,8),wraplength=74,justify="center",width=11,height=2,cursor="hand2",bd=0,highlightthickness=1,highlightbackground=FRAME)
            cell.grid(row=i//3,column=i%3,padx=2,pady=2,sticky="nsew")
            cell.bind("<Button-1>",lambda e,n=n:self.pick_look(n))
            if n!="Không":
                cell.bind("<Button-3>",lambda e,n=n:self._look_fav(kind,n))
                cell.bind("<Button-2>",lambda e,n=n:self._look_fav(kind,n))
            for ev in ("<MouseWheel>","<Button-4>","<Button-5>"):cell.bind(ev,self._look_wheel)
            if n!="Không" and kind in ("vfx","tr"):
                key=(kind,edit_vfx.ID_OF.get(n) if kind=="vfx" else edit_vfx.TRANS_ID.get(n))
                cell.bind("<Enter>",lambda e,k=key:self._tile_play(*k,cells="look"),add="+")
                cell.bind("<Leave>",lambda e:self._tile_stop(),add="+")
            self.look_cells[n]=cell
        for c_ in range(3):grid.columnconfigure(c_,weight=1)
        try:self.look_canvas.yview_moveto(0)
        except (tk.TclError,AttributeError):pass
        self._paint_looks()
        try:self._look_samples(kind)
        except Exception:pass
        title={"flt":"bộ lọc","vfx":"hiệu ứng","tr":"chuyển cảnh"}[kind]
        try:self.look_count.configure(text=("%d %s · bấm để áp, chuột phải = ★ yêu thích"%(len(names)-1,title)) if len(names)>1 else "Không thấy %s nào."%title)
        except tk.TclError:pass
    def _paint_looks(self):
        i=self._look_target();c=self.p["clips"][i] if i is not None else {}
        kind=self.__dict__.get("look_kind","flt")
        cur={"flt":lambda:c.get("flt") or "Không","vfx":lambda:edit_vfx.NAME_OF.get(c.get("vfx"),"Không"),"tr":lambda:edit_vfx.TRANS_NAME.get(c.get("tr"),"Không")}[kind]()
        for n,cell in self.__dict__.get("look_cells",{}).items():
            on=n==cur
            try:cell.configure(bg=MINT if on else PANEL2,fg="#0b0f14" if on else WHITE)
            except tk.TclError:pass
    def _look_samples(self,kind):
        """Anh mau tren o bo loc (tinh, ve ngay bang cong thuc khung xem) / hieu ung video / chuyen canh (dong, do ham xuat tao san)."""
        import edit_tilesamples as TS
        ph=self.__dict__.setdefault("_look_photos",{})
        if kind=="flt":
            base=self.__dict__.get("_scene_img")
            if base is None:
                import tempfile
                p=Path(tempfile.gettempdir())/"autostudio_tile_scene.png";TS.scene(p)
                from PIL import Image as _I
                base=self._scene_img=_I.open(p).convert("RGB").resize((TS.W,TS.W),_I.LANCZOS)
            for n,cell in self.look_cells.items():
                if n=="Không":continue
                key=("flt",n)
                if key not in ph:
                    try:ph[key]=ImageTk.PhotoImage(TS.rounded(edit_adjust.preview(base,dict(flt=n))))
                    except Exception:continue
                cell.configure(image=ph[key],compound="top",width=74,height=96)
            return
        missing=[]
        for n,cell in self.look_cells.items():
            if n=="Không":continue
            k=edit_vfx.ID_OF.get(n) if kind=="vfx" else edit_vfx.TRANS_ID.get(n)
            path=TS.find(kind,k)
            if path is None:missing.append(k);continue
            self._tile_set_poster(kind,k,path,cell=cell)
        if missing and not self.__dict__.get("_tile_busy"):
            self._tile_busy=True
            import threading
            def work(todo=list(missing)):
                try:
                    ff=self.ff()
                    for k in todo:
                        try:path=TS.make(ff,kind,k)
                        except Exception:continue
                        self.q.put(("call",lambda k=k,p=path:self._look_poster_late(kind,k,p)))
                except Exception:pass
                finally:self._tile_busy=False
            threading.Thread(target=work,daemon=True).start()
    def _look_poster_late(self,kind,k,path):
        if self.__dict__.get("look_kind")!=kind:return
        n=edit_vfx.NAME_OF.get(k) if kind=="vfx" else edit_vfx.TRANS_NAME.get(k)
        cell=self.__dict__.get("look_cells",{}).get(n)
        if cell is not None:self._tile_set_poster(kind,k,path,cell=cell)
    def _look_target(self):
        if self.sel and self.sel[0]=="clips" and 0<=self.sel[1]<len(self.p["clips"]) and not self.p["clips"][self.sel[1]].get("gap"):return self.sel[1]
        c=self._clip_at_playhead()
        return next((i for i,o in enumerate(self.p["clips"]) if o is c),None) if c is not None else None
    def pick_look(self,name=None,kind=None):
        """Ap mot bo loc / hieu ung dong / chuyen canh cho clip hang Video (mot buoc hoan tac)."""
        kind=kind or self.look_kind
        if name is None or self._export_lock():return
        if str(name).startswith("⊘"):name="Không"
        i=self._look_target()
        if i is None:self.say("Chọn một clip video trước.");return
        o=copy.copy(self.p["clips"][i])
        if kind=="flt":
            if name=="Không":o.pop("flt",None);o.pop("flta",None)
            elif name in edit_adjust.FILTERS:o["flt"]=name
        elif kind=="vfx":
            k=edit_vfx.ID_OF.get(name)
            if k:o["vfx"]=k
            else:o.pop("vfx",None);o.pop("vfxa",None);o.pop("vfxs",None)
        else:
            k=edit_vfx.TRANS_ID.get(name)
            if k:o["tr"]=k
            else:o.pop("tr",None);o.pop("trd",None)
        if o.get(kind):                                          # kieu CapCut: chon muc nao thi ben phai hien ngay thanh chinh cua muc do
            self._clip_tab="adjust" if kind=="flt" else "fx"
            if kind!="flt":self._canim="combo" if kind=="vfx" else "in"
        look={"flt":("flt","flta"),"vfx":("vfx","vfxa","vfxs")}.get(kind,("tr","trd"))
        if o==self.p["clips"][i]:
            self.sel=("clips",i);self.inspect();self._multi_force(look);return
        self.checkpoint();self.p["clips"][i]=o;self.sel=("clips",i);self.refresh();self._autosave_soon();self._multi_force(look)
        try:self._paint_looks()
        except Exception:pass
    def show_cat(self,key):
        if key=="fx":key="vfx"                                   # ten cu (truoc 2.6.39 Hieu ung / Bo loc / Chuyen canh chung mot trang)
        page="looks" if key in self.LOOK_CATS else key
        for k,pg in self.__dict__.get("cat_pages",{}).items():
            if k==page:pg.pack(fill="both",expand=True)
            else:pg.pack_forget()
        if page=="looks" and self.__dict__.get("look_grid") is not None:self.show_looks(key)
        if key=="tpl" and self.__dict__.get("templates") is not None and not self.templates.built:self.templates.build()
        for k,b in self.__dict__.get("cat_btns",{}).items():
            try:b.configure(kind="flat_on" if k==key else "flat")
            except tk.TclError:pass
        self._cat=key
        reveal=self.__dict__.get("_reveal_cat")
        if reveal is not None:self.after_idle(lambda:reveal(key))
    def make_workarea(self):
        main=self.sides=tk.PanedWindow(self.dock,orient=tk.HORIZONTAL,bd=0,bg=BG,sashwidth=8,sashrelief="flat",opaqueresize=True)
        self.dock.add(main,minsize=155,stretch="always")
        self.media=tk.Frame(main,bg=PANEL,width=self.lib_w,highlightbackground=FRAME,highlightthickness=1)
        self.media.pack_propagate(False)
        main.add(self.media,minsize=120,width=self.lib_w,stretch="never")
        self._make_categories()
        mp=self.cat_pages["media"]
        row=tk.Frame(mp,bg=PANEL);row.pack(fill="x",padx=8,pady=(8,2))
        T.Btn(row,"Nhập",self.add_video,kind="tog",padx=12,pady=5,font=T.FONTB,icon="import").pack(side="left",padx=(0,6))
        for icon_,fn_,tip_ in (("image",self.add_image,"Thêm ảnh / logo"),("video",self.add_video_overlay,"Thêm video chồng"),("mic",self.record_voice,"Ghi âm giọng")):
            T.IconBtn(row,icon_,fn_,tip=tip_,kind="flat",size=30).pack(side="left",padx=1)
        srow_=tk.Frame(mp,bg=PANEL);srow_.pack(fill="x",padx=8,pady=(6,0))            # o tim tep + sap xep (kieu CapCut)
        sbox_=tk.Frame(srow_,bg=PANEL2,highlightthickness=1,highlightbackground=FRAME);sbox_.pack(side="left",fill="x",expand=True)
        self._round_later=[(sbox_,PANEL2,PANEL,7)]
        self._icon_label(sbox_,"search",fallback="⌕").pack(side="left",padx=(6,4))
        self.media_q=tk.StringVar(self,value="");self.media_sort="time"
        tk.Entry(sbox_,textvariable=self.media_q,bg=PANEL2,fg=WHITE,insertbackground=WHITE,relief="flat",bd=0,highlightthickness=0,font=FONTS).pack(side="left",fill="x",expand=True,ipady=3)
        self.media_q.trace_add("write",lambda *a:self.after_idle(self.draw_media_grid))
        self.sort_btn=self._menu(srow_,"",icon="sort",items=[("Theo thứ tự thêm",lambda:self._media_sort("time")),("Theo tên",lambda:self._media_sort("name")),("Theo độ dài",lambda:self._media_sort("dur"))])
        self.sort_btn.pack(side="left",padx=(4,0))
        frow=tk.Frame(mp,bg=PANEL);frow.pack(fill="x",padx=8,pady=(6,2))
        self.media_filter="all";self.filter_btns={}
        for key,label in (("all","Tất cả"),("clips","Video"),("audio","Âm thanh"),("layers","Lớp")):
            fb=tk.Label(frow,text=label,font=FONTS,bg=PANEL,fg=MUTED,padx=6,pady=2,cursor="hand2");fb.pack(side="left")
            fb.bind("<Button-1>",lambda e,k=key:self.set_media_filter(k));self.filter_btns[key]=fb
        self.media_hint=tk.Label(mp,text="",anchor="w",bg=PANEL,fg=MUTED,font=FONTS)
        self.media_hint.pack(fill="x",padx=12,pady=(0,4))
        self.media_grid=tk.Canvas(mp,bg=PANEL,highlightthickness=0,bd=0,height=150)          # luoi hinh thu nho kieu CatCut; bam o = chon lop / clip
        self.media_grid.pack(fill="both",expand=True,padx=(6,4),pady=(0,4))
        self.media_grid.bind("<Configure>",lambda e:self.draw_media_grid())
        self.media_grid.bind("<Button-1>",self._grid_click)
        edit_dragscroll.area(self.media_grid)
        self.media_grid.bind("<MouseWheel>",lambda e:self.media_grid.yview_scroll(-1 if e.delta>0 else 1,"units"))
        self.media_grid.bind("<Button-4>",lambda e:self.media_grid.yview_scroll(-1,"units"))
        self.media_grid.bind("<Button-5>",lambda e:self.media_grid.yview_scroll(1,"units"))
        lw=tk.Frame(mp,bg=PANEL)                                       # danh sach chu (an): giu cho chon / chuyen dung chung voi ✨ Tu dung
        self.media_list=ttk.Treeview(lw,show="tree",style="Tool.Treeview",height=6,selectmode="browse")
        self.media_list.column("#0",width=178,minwidth=120,stretch=True)
        msb=T.RoundScroll(lw,command=self.media_list.yview);self.media_list.configure(yscrollcommand=msb.set)
        msb.pack(side="right",fill="y");self.media_list.pack(side="left",fill="both",expand=True)
        self.media_list.bind("<<TreeviewSelect>>",self.choose_media)
        self.media_stamp=None
        self.keys_hint=tk.Label(self.cat_pages["tools"],text=self.keys_text(),justify="left",anchor="nw",bg=PANEL,fg=MUTED,font=FONTS);self.keys_hint.pack(fill="both",expand=True,padx=12,pady=(5,9))
        self.show_cat("media")
        shell=self.inspector=tk.Frame(main,bg=PANEL,width=self.insp_w,highlightbackground=FRAME,highlightthickness=1)
        writer=self.writer=tk.Frame(main,bg=PANEL,highlightbackground=FRAME,highlightthickness=1)
        main.add(writer,minsize=215,stretch="always")
        main.add(shell,minsize=240,width=self.insp_w,stretch="never")
        self.player_window=None;self.player_geometry=None
        self.player_home=tk.Frame(writer,bg=PANEL);self.player_home.pack(fill="both",expand=True)
        self.player_hint=tk.Frame(writer,bg=PANEL)
        self._button(self.player_hint,"Gắn lại Trình phát",self.dock_player).pack(expand=True)
        self._home_controls=self._player_controls(self.player_home)
        self._use_player(self._home_controls)
        self.own_player_on=False;self.own_win=None;self.own_canvas=None;self._own_geo=None;self._own_after=None
        self.bind("<Unmap>",self._player_page_unmap,add="+")
        if self._load_pref("player_own_window",False):self.after(600,lambda:self.set_own_player(True,save=False))     # lan truoc dang bat: bat lai
        self.ins=tk.StringVar(value="Chọn một lớp trên timeline để chỉnh")
        tk.Label(shell,textvariable=self.ins,bg=PANEL,fg=WHITE,font=FONTB,anchor="w").pack(fill="x",padx=12,pady=(7,8))
        # Phan hang chinh sua nam trong vung cuon: man hinh thap (laptop 768px) van cuon toi o cuoi, nut Luu / Ap ca bai / ⋯ luon hien o chan.
        self.scroll_view=tk.Canvas(shell,bg=PANEL,highlightthickness=0,bd=0,width=270,height=120,yscrollincrement=24)
        self.scroll_bar=T.RoundScroll(shell,command=self.scroll_view.yview)
        self.scroll_view.configure(yscrollcommand=self.scroll_bar.set)
        pane=self.inspector_body=tk.Frame(self.scroll_view,bg=PANEL)
        self.scroll_window=self.scroll_view.create_window(0,0,anchor="nw",window=pane)
        self.scroll_view.bind("<Configure>",self.fit_inspector);pane.bind("<Configure>",self.fit_inspector)
        self.inspect_rows={}
        # Hai o gon tren mot hang de bang chinh du cho man hinh thap (laptop 1366x768): thoi gian, co chu + do mo, toc do + am luong.
        PAIRS={"start":("end","Bắt đầu (s)","Kết thúc (s)")}
        SECOND={v[0] for v in PAIRS.values()}
        self.pair_halves={}
        self.slide_vars={}
        self.gloss={}
        self.rows_top=tk.Frame(pane,bg=PANEL,height=1);self.rows_top.pack(fill="x")          # moc dau bang: thanh tab cua lop chu nam ngay tren cung (kieu CapCut)
        self.text_tabs=tk.Frame(pane,bg=PANEL);self.text_tab_labels={};self._text_tab="edit"      # lop chu: tab «Văn bản» (sua chu, kieu, hieu ung) | «Đọc văn bản» (chuyen thanh giong noi)
        for key,label in (("edit","Văn bản"),("anim","Hoạt ảnh"),("tts","Đọc")):
            lb=tk.Label(self.text_tabs,text=label,bg=PANEL,fg=MUTED,font=FONTB,padx=12,pady=4,cursor="hand2")
            lb.pack(side="left",padx=(0,4));lb.bind("<Button-1>",lambda e,k=key:self.show_text_tab(k));self.text_tab_labels[key]=lb
        self.text_sub=tk.Frame(pane,bg=PANEL2);self.text_sub_btns={};self._text_sub="basic"       # nhu CatCut «Basic | Effects»
        for key,label in (("basic","Cơ bản"),("bubble","Bong bóng"),("fx","Hiệu ứng")):          # nhu CapCut «Basic | Bubble | Effects»
            b=T.Btn(self.text_sub,label,lambda k=key:self.show_text_sub(k),kind="tog",padx=2,pady=4,font=FONTS,minwidth=72)
            b.pack(side="left",fill="x",expand=True,padx=2,pady=2);self.text_sub_btns[key]=b
        self.clip_tabs=tk.Frame(pane,bg=PANEL);self.clip_tab_labels={};self._clip_tab="basic"       # clip / video chong: tab kieu CapCut «Video | Âm thanh | Tốc độ | Điều chỉnh | Hiệu ứng»
        for key,label in self.CLIP_TABS:
            lb=tk.Label(self.clip_tabs,text=label,bg=PANEL,fg=MUTED,font=(UI,8,"bold"),padx=3,pady=4,cursor="hand2")
            lb.grid(row=0,column=len(self.clip_tab_labels),padx=(0,1));lb.bind("<Button-1>",lambda e,k=key:self.show_clip_tab(k));self.clip_tab_labels[key]=lb
        self.clip_sub=tk.Frame(pane,bg=PANEL2);self.clip_sub_labels={}       # tab «Video»: «Cơ bản» | «Mặt nạ»
        for key,label in (("basic","Cơ bản"),("bg","Xóa nền"),("mask","Mặt nạ"),("smooth","Làm mịn")):
            lb=tk.Label(self.clip_sub,text=label,bg=PANEL2,fg=MUTED,font=FONTS,pady=4,cursor="hand2")
            lb.pack(side="left",fill="x",expand=True);lb.bind("<Button-1>",lambda e,k=key:self.show_clip_tab(k));self.clip_sub_labels[key]=lb
        self._make_mask_box(pane)
        self.clip_audio_box=tk.Frame(pane,bg=PANEL)            # tab «Âm thanh» cua clip: giam on, tach am thanh / giong
        arow_=tk.Frame(self.clip_audio_box,bg=PANEL);arow_.pack(anchor="w",pady=(4,2))
        self.clip_dn=tk.BooleanVar(value=False);self.clip_stab=tk.BooleanVar(value=False)
        self._dn2=Switch(arow_,"Giảm tiếng ồn",self.clip_dn,font=FONTS);self._dn2.pack(side="left")
        for w_ in (self._dn2.cv,self._dn2.lb):w_.bind("<ButtonRelease-1>",lambda e:self.after(30,lambda:self.set_clip_flag("dn",self.clip_dn.get())),add="+")
        lrow_=tk.Frame(self.clip_audio_box,bg=PANEL);lrow_.pack(anchor="w",pady=(2,2))
        self.clip_ln=tk.BooleanVar(value=False)
        self._ln=Switch(lrow_,"Chuẩn hóa độ lớn",self.clip_ln,font=FONTS);self._ln.pack(side="left")
        for w_ in (self._ln.cv,self._ln.lb):w_.bind("<ButtonRelease-1>",lambda e:self.after(30,lambda:self.set_clip_flag("ln",self.clip_ln.get())),add="+")
        brow_=tk.Frame(self.clip_audio_box,bg=PANEL);brow_.pack(anchor="w",pady=(2,2))
        T.Btn(brow_,"Tách âm thanh",lambda:self.detach_audio(),kind="soft",padx=8,pady=4,font=FONTS,icon="split_audio").pack(side="left")
        T.Btn(brow_,"Tách giọng / nhạc",lambda:self.split_vocals(),kind="soft",padx=8,pady=4,font=FONTS,icon="wave").pack(side="left",padx=(6,0))
        T.Btn(self.clip_audio_box,"Tự cắt khoảng lặng / «ờ, à»",lambda:self.auto_cut_dialog(),kind="soft",padx=8,pady=4,font=FONTS,icon="autocut").pack(anchor="w",pady=(2,2))
        self._make_clip_anim(pane)
        self.align_box=tk.Frame(pane,bg=PANEL)                # can le kieu CapCut: trai / giua / phai / tren / giua / duoi
        tk.Label(self.align_box,text="Căn lề",bg=PANEL,fg=MUTED,anchor="w",width=11,font=FONTS).pack(side="left")
        for k,tip_ in (("l","Căn trái"),("cx","Căn giữa ngang"),("r","Căn phải"),("t","Căn trên"),("cy","Căn giữa dọc"),("b","Căn dưới")):
            T.IconBtn(self.align_box,"al_"+k,lambda k=k:self.align_to(k),tip=tip_,kind="flat",size=27).pack(side="left",padx=0)
        self.smooth_box=tk.Frame(pane,bg=PANEL)               # tab «Làm mịn»: lam min da, cai thien chat luong, on dinh hinh
        r_=tk.Frame(self.smooth_box,bg=PANEL);r_.pack(fill="x",pady=2)
        self.sm_var=tk.StringVar(self,value="0")
        edit_slider.GlossSlider(r_,self.sm_var,0,100,step=1,fmt="%d",default=0,label="Làm mịn da",live=lambda v:self.set_clip_num("sm",v),done=lambda:self.set_clip_num("sm",None,final=True),width=100).pack(fill="x")
        self.skw_var=tk.StringVar(self,value="0");self.skr_var=tk.StringVar(self,value="0")
        for key,label,var in (("skw","Trắng da",self.skw_var),("skr","Hồng hào",self.skr_var)):
            r_=tk.Frame(self.smooth_box,bg=PANEL);r_.pack(fill="x",pady=2)
            edit_slider.GlossSlider(r_,var,0,100,step=1,fmt="%d",default=0,label=label,live=lambda v,k=key:self.set_clip_num(k,v),done=lambda k=key:self.set_clip_num(k,None,final=True),width=100).pack(fill="x")
        tk.Label(self.smooth_box,text="Làm đẹp nhanh",bg=PANEL,fg=MUTED,anchor="w",font=(UI,8)).pack(fill="x",pady=(4,0))
        br_=tk.Frame(self.smooth_box,bg=PANEL);br_.pack(fill="x")
        for k,(label,vals) in enumerate(self.BEAUTY):
            T.Btn(br_,label,lambda v=vals:self.set_beauty(v),kind="soft",padx=6,pady=4,font=FONTS).grid(row=k//2,column=k%2,padx=2,pady=2,sticky="ew")
        br_.columnconfigure(0,weight=1);br_.columnconfigure(1,weight=1)
        T.Btn(self.smooth_box,"Áp cho mọi clip",self.beauty_all,kind="soft",padx=8,pady=4,font=FONTS).pack(anchor="w",padx=2,pady=(2,4))
        self.enh_var=tk.BooleanVar(value=False);self.stab2_var=tk.BooleanVar(value=False)
        for text,var,key in (("Cải thiện chất lượng",self.enh_var,"enh"),("Ổn định hình ảnh",self.stab2_var,"stab")):
            r_=tk.Frame(self.smooth_box,bg=PANEL);r_.pack(fill="x",pady=2)
            sw_=Switch(r_,text,var,font=FONTS);sw_.pack(side="left")
            for w_ in (sw_.cv,sw_.lb):w_.bind("<ButtonRelease-1>",lambda e,k=key,v=var:self.after(30,lambda:self.set_clip_opt(k,v.get())),add="+")
        self.bgtab_box=tk.Frame(pane,bg=PANEL)
        self.bgtab_hint=tk.Label(self.bgtab_box,text="",bg=PANEL,fg=MUTED,anchor="w",justify="left",wraplength=240,font=(UI,8));self.bgtab_hint.pack(fill="x")
        self.cut_box=tk.Frame(self.bgtab_box,bg=PANEL)     # clip hang Video: xoa nen nguoi, chon nen thay the (kieu CapCut «Xóa nền» + «Nền»)
        cr=tk.Frame(self.cut_box,bg=PANEL);cr.pack(fill="x",pady=(4,2))
        for k,(lab,fill) in enumerate((("Nền đen","black"),("Nền mờ","blur"),("Nền màu…","color"),("Nền ảnh…","image"))):
            T.Btn(cr,lab,lambda f=fill:self.cut_clip_bg(f),kind="soft",padx=8,pady=5,font=FONTS).grid(row=k//2,column=k%2,padx=2,pady=2,sticky="ew")
        cr.columnconfigure(0,weight=1);cr.columnconfigure(1,weight=1)
        T.Btn(self.cut_box,"Lấy lại nền gốc",self.restore_clip_bg,kind="soft",padx=8,pady=4,font=FONTS).pack(anchor="w",padx=2,pady=(2,0))
        self.curve_box=tk.Frame(pane,bg=PANEL);self.curve_cells={}        # tab «Tốc độ»: o duong cong toc do (kieu CapCut «Đường cong»)
        tk.Label(self.curve_box,text="ĐƯỜNG CONG TỐC ĐỘ",bg=PANEL,fg=MINT,anchor="w",font=(UI,8,"bold")).pack(fill="x",pady=(6,2))
        cg=tk.Frame(self.curve_box,bg=PANEL);cg.pack(fill="x")
        for k,name in enumerate(("Không",)+tuple(core.SPEED_CURVES)+("Tùy chỉnh",)):
            lab={"Không":"⊘ Bỏ","Tùy chỉnh":"✎ Tùy chỉnh…"}.get(name,"📈 "+name)
            cell=tk.Label(cg,text=lab,bg=PANEL2,fg=WHITE,font=(UI,8),width=10,height=2,cursor="hand2",highlightthickness=1,highlightbackground=FRAME,wraplength=80)
            cell.grid(row=k//3,column=k%3,padx=2,pady=2,sticky="nsew")
            cell.bind("<Button-1>",lambda e,n=name:self.apply_curve(None) if n=="Không" else (self.curve_dialog() if n=="Tùy chỉnh" else self.apply_curve(n)))
            self.curve_cells[name]=cell
        for c_ in range(3):cg.columnconfigure(c_,weight=1)
        self.anim_tiles=tk.Frame(pane,bg=PANEL);self.anim_tile_cells={}        # tab «Hoạt ảnh» kieu CapCut: o bam, o ⊘ dau tien de bo; bam la xem chay ngay
        for field,title,names in (("anim_in","VÀO",core.TEXT_ENTER),("anim_loop","LẶP",core.TEXT_LOOP),("anim_out","RA",core.TEXT_EXIT)):
            tk.Label(self.anim_tiles,text=title,bg=PANEL,fg=MUTED,anchor="w",font=(UI,8,"bold")).pack(fill="x",pady=(6,2))
            grid=tk.Frame(self.anim_tiles,bg=PANEL);grid.pack(fill="x")
            for k,name in enumerate(names):
                lab="⊘ Bỏ" if name=="Không" else name
                cell=tk.Label(grid,text=lab,bg=PANEL2,fg=WHITE,font=(UI,8),wraplength=74,justify="center",width=11,height=2,cursor="hand2",bd=0,highlightthickness=1,highlightbackground=FRAME)
                cell.grid(row=k//3,column=k%3,padx=2,pady=2,sticky="nsew")
                cell.bind("<Button-1>",lambda e,f=field,n=name:self.pick_anim(f,n))
                if name!="Không":                              # re chuot vao o: chay hinh dong mau (do ham xuat tao, kieu CapCut)
                    cell.bind("<Enter>",lambda e,f=field,n=name:self._tile_play(f,n),add="+")
                    cell.bind("<Leave>",lambda e,f=field,n=name:self._tile_stop(f,n),add="+")
                self.anim_tile_cells[(field,name)]=cell
            for c_ in range(3):grid.columnconfigure(c_,weight=1)
        for name,caption in (("text","Nội dung"),("font","Phông chữ"),("size","Cỡ chữ (%)"),("start",""),("end",""),("opacity","Độ mờ"),("rot","Xoay"),("bg_round","Bo góc nền"),("speed","Tốc độ"),("gain","Âm lượng"),("voice_fx","Bộ lọc giọng"),("voice_eff","Hiệu ứng giọng"),("semitones","Tông giọng"),("adj_fi","Mờ dần vào"),("adj_fo","Mờ dần ra"),("strength","Độ mờ"),
                             ("anim_in","Hiệu ứng vào"),("anim_loop","Hiệu ứng lặp"),("anim_out","Hiệu ứng ra"),("anim_di","Thời lượng vào"),("anim_do","Thời lượng ra"),
                             ("zoom","Thu phóng"),("ox","Lệch ngang"),("oy","Lệch dọc"),
                             ("sec_adj","MÀU SẮC"),("adj_flt","Bộ lọc màu"),("adj_flta","Cường độ lọc"),("adj_br","Độ sáng"),("adj_ct","Tương phản"),("adj_sa","Bão hòa"),("adj_wm","Độ ấm"),("adj_hu","Sắc độ"),
                             ("sec_fx","HIỆU ỨNG"),("adj_vfx","Hiệu ứng động"),("adj_vfxa","Cường độ"),("adj_vfxs","Tốc độ hiệu ứng"),*(("adj_"+k,edit_fx.LABELS[k]) for k in edit_fx.KEYS),
                             ("sec_tr","CHUYỂN CẢNH"),("adj_tr","Chuyển cảnh vào"),("adj_trd","Thời lượng"),
                             ("adj_turn","Xoay (độ)"),
                             ("shp_t","Hình vẽ"),("shp_fill","Màu nền"),("shp_fill2","Màu thứ hai"),("shp_gdir","Chuyển màu"),("shp_line","Màu viền"),("shp_lw","Viền dày (%)"),("shp_rad","Bo góc (%)")):
            if name in SECOND:continue
            r=tk.Frame(pane,bg=PANEL); r.pack(fill="x",padx=10,pady=2)
            self.inspect_rows[name]=r
            if name in PAIRS:
                other,c1,c2=PAIRS[name]
                self.inspect_rows[other]=r
                for key,cap,side in ((name,c1,"left"),(other,c2,"right")):
                    half=tk.Frame(r,bg=PANEL);half.pack(side=side)
                    tk.Label(half,text=cap,bg=PANEL,fg=MUTED,anchor="w",width=9,font=FONTS).pack(side="left")
                    box=T.entry(half,self.fields[key],width=6,font=FONT);box.pack(side="left",padx=(2,0));box.bind("<Return>",lambda e:self.apply());box.bind("<FocusOut>",lambda e:self._auto_apply(),add="+")
                    self.pair_halves[key]=(half,side)
                continue
            if name=="text":
                self.text_box=edit_ask.TextBox(r,self.fields[name],rows=4,width=16)
                scroll=T.RoundScroll(r,command=self.text_box.yview)
                scroll.configure(height=24)                         # Canvas mac dinh cao ~265 px: day o chu xuong duoi, de lai khoang trong
                self.text_box.configure(yscrollcommand=scroll.set)
                scroll.pack(side="right",fill="y")
                self.text_box.pack(side="left",fill="x",expand=True)
                def save_text(_event):
                    self.apply()
                    return "break"
                for key in ("Return","KP_Enter"):self.text_box.bind("<Control-"+key+">",save_text)
                self.fields["text"].trace_add("write",self._text_changed)               # go chu la ap len khung xem ngay (khong phai doi bam «Lưu»)
                self.text_box.bind("<FocusOut>",lambda e:self.live_text(),add="+")
                continue
            if name.startswith("sec_"):                          # tieu de nhom (MAU SAC / HIEU UNG)
                tk.Label(r,text=caption,bg=PANEL,fg=MINT,anchor="w",font=(UI,8,"bold")).pack(fill="x",pady=(6,0));continue
            if name=="speed":                                   # toc do: MOT thanh keo kieu CapCut (keo la doi, bam dup = ve 1×), so hien ben phai
                self.speed_bar=edit_slider.GlossSlider(r,self.fields["speed"],core.SPEED_MIN,core.SPEED_MAX,step=.05,fmt=lambda v:"%.2f×"%v,
                                                       default=lambda:self._speed_base(),live=None,done=self._speed_done,width=100,label=caption)
                self.speed_bar.pack(fill="x");self.gloss["speed"]=self.speed_bar
                self.speed_buttons=[];self.speed_kind=None
                continue
            if name in self.GLOSS:                              # thanh keo bong nho (edit_slider): keo la thay doi, bam dup = dat lai
                lo,hi,step,fmt,zero,default,live=self.GLOSS[name]
                bar=edit_slider.GlossSlider(r,self.fields[name],lo,hi,step=step,fmt=fmt,zero=zero,default=self._gain_default if name=="gain" else default,
                                            live=(lambda v,n=name:self.live_param(n)) if live else None,done=lambda n=name:self.param_done(n),width=100,label=caption)
                bar.pack(fill="x");self.gloss[name]=bar;continue
            if name in self.SLIDERS:
                lo,hi,fmt=self.SLIDERS[name]
                var=self.slide_vars[name]=tk.DoubleVar(self,value={"opacity":hi,"rot":0}.get(name,16))
                edit_slider.GlossSlider(r,var,lo,hi,step=1,fmt=fmt,default=None,done=lambda n=name:self.slider_done(n),width=100,label=caption).pack(fill="x")
                var.trace_add("write",lambda *a,n=name:self.slider_live(n))
                continue
            tk.Label(r,text=caption,bg=PANEL,fg=MUTED,anchor="w",width=14,font=FONTS).pack(side="left")
            bundle=list(core.bundled_fonts())
            if name=="font":                                      # chon font kieu CapCut: bam thang vao o la hien danh sach, khong mui ten
                picker=self.font_picker=edit_fontpick.FontPicker(r,self.fields["font"],bundle+sorted(set(font.families(self))-set(bundle)),files={k:str(v) for k,v in core.bundled_fonts().items()},command=self.apply_font)
                picker.pack(side="right",fill="x",expand=True,padx=(4,0));continue
            options={"anim_in":core.ENTER,"anim_loop":core.LOOP,"anim_out":core.EXIT,"voice_fx":core.VOICE_CHOICES,"voice_eff":core.VOICE_EFFECT_CHOICES,"adj_flt":edit_adjust.FILTER_NAMES,"adj_vfx":edit_vfx.NAMES,"adj_tr":edit_vfx.TRANS_NAMES,"shp_t":edit_shapes.NAMES,"shp_fill":edit_shapes.COLOR_NAMES,"shp_fill2":edit_shapes.COLOR_NAMES,"shp_gdir":edit_shapes.GDIR_NAMES,"shp_line":edit_shapes.COLOR_NAMES,"adj_turn":tuple(str(t) for t in edit_adjust.TURNS)}.get(name)
            if name.startswith("anim_"):self.__dict__.setdefault("anim_combos",{})
            obj=ttk.Combobox(r,textvariable=self.fields[name],values=options,width=13,state="readonly" if name.startswith("anim_") or name in ("voice_fx","voice_eff","adj_flt","adj_vfx","adj_tr","adj_turn","shp_t","shp_gdir") else "normal") if options is not None else T.entry(r,self.fields[name],width=15,font=FONT)
            obj.pack(side="right",fill="x",expand=True,padx=(4,0));obj.bind("<Return>",lambda e:self.apply())
            obj.bind("<FocusOut>",lambda e:self._auto_apply(),add="+")          # go xong roi bam ra cho khac: tu ap + tu luu (khong con nut «Lưu»)
            if name.startswith("anim_"):self.anim_combos[name]=obj
            if options is not None:obj.bind("<<ComboboxSelected>>",lambda e:self.apply())
        self.rows_end=tk.Frame(pane,bg=PANEL,height=1);self.rows_end.pack(fill="x")      # moc: cac hang duoc pack `before` no
        self.color_buttons=tk.Frame(pane,bg=PANEL)           # tab «Dieu chinh»: HSL theo dai mau va duong cong mau (kieu CapCut)
        T.Btn(self.color_buttons,"HSL (8 màu)",lambda:self.color_dialog("hsl"),kind="soft",padx=10,pady=5,font=FONTS).pack(side="left")
        T.Btn(self.color_buttons,"Đường cong màu",lambda:self.color_dialog("curve"),kind="soft",padx=10,pady=5,font=FONTS).pack(side="left",padx=(6,0))
        self.voice_buttons=tk.Frame(pane,bg=PANEL)
        self.voice_listen=T.Btn(self.voice_buttons,"▶ Nghe thử",self.listen_voice,kind="soft",padx=8,pady=4,font=FONTS)
        self.voice_listen.pack(side="left")
        self.voice_listening=False
        self.voice_all=T.Btn(self.voice_buttons,"⇉ Áp cho tất cả giọng",self.apply_voice_all,kind="soft",padx=8,pady=4,font=FONTS)
        self.voice_all.pack(side="left",padx=(6,0))
        T.Btn(self.voice_buttons,"Tách giọng / nhạc",self.split_vocals,kind="soft",padx=8,pady=4,font=FONTS,icon="wave").pack(side="left",padx=(6,0))
        self.tts_buttons=tk.Frame(pane,bg=PANEL)             # lop chu: doc bang giong CapCut (giong + toc do dang chon o tab Long tieng)
        self.tts_voice=tk.StringVar(value=TTS_AUTO)
        self.tts_combo=ttk.Combobox(self.tts_buttons,textvariable=self.tts_voice,values=(TTS_AUTO,),state="readonly",width=20,postcommand=self._tts_voices)      # giu danh sach giong (khong hien: chon bang luoi)
        self._make_voice_grid(self.tts_buttons)          # kho giong dang LUOI kieu CapCut (o tron dai dien + ten, nhom, o tim, ★ yeu thich); nut doc ghim o day bang
        under=tk.Frame(self.tts_buttons,bg=PANEL);under.pack(fill="x",pady=(0,4))
        T.Btn(under,"Đọc tất cả phụ đề",lambda:self.read_text_layers("all"),kind="soft",padx=8,pady=4,font=FONTS).pack(side="left")
        T.Btn(under,"＋ Giọng clone ★",self.add_clone_voice,kind="soft",padx=8,pady=4,font=FONTS).pack(side="left",padx=(6,0))
        self.tts_fx=tk.StringVar(value="Không");self.tts_pitch=tk.StringVar(value="0");self.tts_gain=tk.StringVar(value="1");self.tts_speed=tk.StringVar(value="1")      # kieu giong cho clip MOI (sau do tung clip van chinh rieng o bang tren)
        self.tts_eff=tk.StringVar(value="Không");self.tts_pitch_on=tk.BooleanVar(value=False)      # tab «Đọc văn bản» chi chon giong roi doc; cao do / toc do / am luong / bo loc / hieu ung chinh o line giong sau khi doc
        tk.Label(self.tts_buttons,text="Đọc xong, bấm vào line giọng để chỉnh cao độ, tốc độ, âm lượng, bộ lọc và hiệu ứng.",bg=PANEL,fg=MUTED,font=(UI,8),anchor="w",justify="left",wraplength=240).pack(fill="x",pady=(2,0))
        tk.Frame(self.tts_buttons,bg=FRAME,height=1).pack(fill="x",pady=(6,2))
        self.xform_buttons=tk.Frame(pane,bg=PANEL)           # clip hang Video: dua hinh ve vua khung / lap day khung (keo / co gian ngay trong khung xem)
        xrow=tk.Frame(self.xform_buttons,bg=PANEL);xrow.pack(anchor="w")
        T.Btn(xrow,"Vừa khung",lambda:self.fit_clip("fit"),kind="soft",padx=8,pady=4,font=FONTS).pack(side="left")
        T.Btn(xrow,"Lấp đầy khung",lambda:self.fit_clip("fill"),kind="soft",padx=8,pady=4,font=FONTS).pack(side="left",padx=(6,0))
        T.Btn(xrow,"Đặt lại",self.reset_adjust,kind="soft",padx=8,pady=4,font=FONTS).pack(side="left",padx=(6,0))
        arow=tk.Frame(self.xform_buttons,bg=PANEL);arow.pack(anchor="w",pady=(4,0))          # «Ap cho moi clip»: bat thi keo / thu phong 1 clip la ca hang Video theo
        Switch(arow,"Áp cho mọi clip",self.xform_all,font=FONTS).pack(side="left")
        T.Btn(arow,"Áp ngay",self.apply_xform_all,kind="soft",padx=8,pady=4,font=FONTS).pack(side="left",padx=(10,0))
        crow=tk.Frame(self.xform_buttons,bg=PANEL);crow.pack(anchor="w",pady=(6,0))          # cong cu clip kieu CapCut: cat khung, dong bang khung hinh, tach am thanh
        T.Btn(crow,"Cắt khung",self.crop_dialog,kind="soft",padx=5,pady=4,font=FONTS,icon="crop").pack(side="left")
        T.Btn(crow,"Đóng băng",self.freeze_frame,kind="soft",padx=5,pady=4,font=FONTS,icon="freeze").pack(side="left",padx=(3,0))
        T.Btn(crow,"Tách tiếng",self.detach_audio,kind="soft",padx=5,pady=4,font=FONTS,icon="split_audio").pack(side="left",padx=(3,0))
        srow=tk.Frame(self.xform_buttons,bg=PANEL);srow.pack(anchor="w",pady=(4,0))
        for text,var,key in (("Giảm tiếng ồn",self.clip_dn,"dn"),("Ổn định hình",self.clip_stab,"stab")):
            sw=Switch(srow,text,var,font=FONTS);sw.pack(side="left",padx=(0,14))
            for w_ in (sw.cv,sw.lb):w_.bind("<ButtonRelease-1>",lambda e,k=key,v=var:self.after(30,lambda:self.set_clip_flag(k,v.get())),add="+")
        self.kf_bar=tk.Frame(pane,bg=PANEL)                # khung hinh chinh kieu CapCut: ◆ them / bo diem o vach phat, ◀ ▶ nhay toi diem truoc / sau
        tk.Label(self.kf_bar,text="KHUNG HÌNH CHÍNH",bg=PANEL,fg=MINT,anchor="w",font=(UI,8,"bold")).pack(fill="x",pady=(4,2))
        kr=tk.Frame(self.kf_bar,bg=PANEL);kr.pack(fill="x")
        T.Btn(kr,"◀",lambda:self.kf_jump(-1),kind="soft",padx=8,pady=4,font=FONTS).pack(side="left")
        self.kf_btn=T.Btn(kr,"◆ Thêm điểm",self.toggle_keyframe,kind="soft",padx=10,pady=4,font=FONTS);self.kf_btn.pack(side="left",padx=(6,0))
        T.Btn(kr,"▶",lambda:self.kf_jump(1),kind="soft",padx=8,pady=4,font=FONTS).pack(side="left",padx=(6,0))
        self.kf_info=tk.Label(self.kf_bar,text="",bg=PANEL,fg=MUTED,anchor="w",justify="left",wraplength=240,font=(UI,8));self.kf_info.pack(fill="x",pady=(2,0))
        self.track_box=tk.Frame(pane,bg=PANEL)            # chu / nhan dan / anh / che mo: «Bám theo vật» (kieu CapCut «Theo dõi»)
        self.track_btn=T.Btn(self.track_box,"Bám theo vật",self.start_track,kind="soft",padx=8,pady=4,font=FONTS,icon="scan");self.track_btn.pack(side="left")
        T.Btn(self.track_box,"Bỏ bám",self.clear_track,kind="soft",padx=8,pady=4,font=FONTS).pack(side="left",padx=(6,0))
        self.bg_tools=tk.Frame(pane,bg=PANEL)              # anh / video chong: «👤 Xóa nền người» (kieu CapCut «Xóa nền tự động»)
        self.bg_btn=T.Btn(self.bg_tools,"Xóa nền người",self.remove_person_bg,kind="soft",padx=8,pady=4,font=FONTS,icon="person");self.bg_btn.pack(side="left")
        T.Btn(self.bg_tools,"Bỏ",self.undo_person_bg,kind="soft",padx=8,pady=4,font=FONTS).pack(side="left",padx=(6,0))
        self.blend_box=tk.Frame(pane,bg=PANEL)             # anh / video chong: che do hoa tron (kieu CapCut «Hòa trộn»)
        tk.Label(self.blend_box,text="Hòa trộn",bg=PANEL,fg=MUTED,anchor="w",width=11,font=FONTS).pack(side="left")
        self.blend_btn=T.Btn(self.blend_box,"Thường  ▾",lambda:self._popup(self._blend_menu,self.blend_btn),kind="tog",padx=8,pady=3,font=FONTS,minwidth=130)
        self.blend_btn.pack(side="left");self._blend_menu=self._new_menu()
        for mode_,name_ in edit_blend.MODES:self._blend_menu.add_command(label=name_,command=lambda m=mode_:self.set_blend(m))
        self.layer_tools=tk.Frame(pane,bg=PANEL)           # video chong: xoa nen mau (phong xanh) kieu CapCut «Xóa nền màu»
        ckrow=tk.Frame(self.layer_tools,bg=PANEL);ckrow.pack(fill="x")
        tk.Label(ckrow,text="Xóa nền màu",bg=PANEL,fg=MUTED,anchor="w",width=11,font=FONTS).pack(side="left")
        self.ck_var=tk.StringVar(value="Không")
        ck=ttk.Combobox(ckrow,textvariable=self.ck_var,values=("Không",)+tuple(core.CHROMA),state="readonly",width=10);ck.pack(side="left")
        ck.bind("<<ComboboxSelected>>",lambda e:self.set_layer_key())
        self.ck_sim=tk.DoubleVar(value=.14)
        edit_slider.GlossSlider(self.layer_tools,self.ck_sim,.02,.5,step=.01,fmt=lambda v:"%d"%round(v*100),default=.14,live=lambda v:self.set_layer_key(),width=160).pack(fill="x",pady=(3,0))
        self.pitch_control=Switch(pane,"Cao độ",self.pitch,font=FONTS)         # kieu CapCut: bat = doi toc do thi cao do doi theo; tat = giu nguyen giong
        for w_ in (self.pitch_control.cv,self.pitch_control.lb):w_.bind("<ButtonRelease-1>",lambda e:self.after(30,self.apply),add="+")
        self.palette_box=tk.Frame(pane,bg=PANEL)             # tab «Cơ bản»: B I U, hoa / thuong, mau, gian chu, cong, xoay
        self.fx_box=tk.Frame(pane,bg=PANEL)                  # tab «Hiệu ứng»: kieu chu dung san, vien, nen, ruc sang, bong
        self.bub_box=tk.Frame(pane,bg=PANEL)                 # tab «Bong bóng»: o mau hinh bong bong
        self.preset_caption=tk.Label(self.fx_box,text="KIỂU CHỮ",bg=PANEL,fg=MUTED,anchor="w",font=(UI,8,"bold"))
        self.preset_caption.pack(fill="x",padx=2,pady=(1,3))
        tilegrid=tk.Frame(self.fx_box,bg=PANEL);tilegrid.pack(fill="x")
        self.tile_more=tk.Frame(self.fx_box,bg=PANEL)                 # 2.6.35: hon 100 kieu chu, an bot cho gon (bam «Xem tất cả kiểu chữ»)
        self.tile_toggle=tk.Label(self.fx_box,text="▾ Xem tất cả %d kiểu chữ"%len(core.LOOKS),bg=PANEL,fg=MINT,font=FONTS,cursor="hand2",anchor="w")
        self.tile_toggle.pack(fill="x",padx=2,pady=(3,0));self.tile_toggle.bind("<Button-1>",lambda e:self.toggle_more_looks())
        self.tiles=[]
        nb=len(core.BASIC_LOOKS)
        NONE_LOOK="⊘"                                        # o «⊘ Bỏ» dau luoi kieu chu (kieu CapCut): ve chu thuong, khong vien / nen
        for i,look in enumerate((NONE_LOOK,)+tuple(core.LOOKS)):
            i-=1
            grid,k=(tilegrid,i+1) if i<nb else (self.tile_more,i-nb)
            tile=tk.Canvas(grid,height=29,width=29,bg=PANEL,highlightthickness=0,bd=0,cursor="hand2",takefocus=True)
            tile.grid(row=k//6,column=k%6,padx=2,pady=2,sticky="ew")
            grid.grid_columnconfigure(k%6,weight=1)
            tile.bind("<Configure>",lambda e,k=look:self.draw_tiles(k))
            tile.bind("<Button-1>",lambda e,k=look:self.choose_preset(k))
            tile.bind("<Return>",lambda e,k=look:self.choose_preset(k))
            tile.bind("<space>",lambda e,k=look:self.choose_preset(k))
            tile.bind("<Enter>",lambda e,k=look:self.preset_caption.configure(text="Bỏ kiểu chữ" if k=="⊘" else k))
            tile.bind("<Leave>",lambda e:self.show_preset_name())
            self.tiles.append((look,tile))
        self._make_txs_box(self.palette_box,self.fx_box)
        self.inspect_actions=tk.Frame(shell,bg=PANEL);self.inspect_actions.pack(side="bottom",fill="x",padx=9,pady=(6,8))
        self.scroll_view.pack(side="left",fill="both",expand=True)
        self.apply_button=self._button(self.inspect_actions,"Lưu",self.apply)          # 2.6.38: khong hien nua - moi o / thanh keo / cong tac tu ap va tu luu
        self.all_button=self._button(self.inspect_actions,"Áp cả bài",self.preset_all,accent=True)
        self._more_menu=self._new_menu()
        self.more=self._button(self.inspect_actions,"Thêm ▾",lambda:self._popup(self._more_menu,self.more))
        self.more.pack(side="right",padx=1)
        self.tts_read=T.Btn(self.inspect_actions,"Chuyển thành giọng nói",lambda:self.read_text_layers("sel"),kind="cyan",padx=10,pady=5,font=T.FONTB,icon="volume")      # CapCut «Bắt đầu đọc»: ghim o day, khong phai cuon tim
        self.bind_inspector_wheel(self.scroll_view)
        edit_dragscroll.area(self.scroll_view)
    def fit_inspector(self,event=None):
        view,body=self.scroll_view,self.inspector_body
        need,have,wide=body.winfo_reqheight(),view.winfo_height(),view.winfo_width()
        if have<=1 or wide<=1:return
        view.itemconfigure(self.scroll_window,width=wide)
        view.configure(scrollregion=(0,0,wide,max(need,have)))
        if need>have+1:
            if not self.scroll_bar.winfo_ismapped():self.scroll_bar.pack(side="right",fill="y",before=self.scroll_view)
        elif self.scroll_bar.winfo_ismapped():
            self.scroll_bar.pack_forget();view.yview_moveto(0)
    def wheel_inspector(self,e):
        if self.scroll_bar.winfo_ismapped():
            step=-1 if (getattr(e,"delta",0)>0 or e.num==4) else 1
            self.scroll_view.yview_scroll(step,"units")
        return "break"
    def bind_inspector_wheel(self,widget):
        """Cuon bang con lan chuot tren nen / nhan; khong gan cho o nhap, hop chon (con lan doi gia tri) hay o kieu chu."""
        if isinstance(widget,(tk.Frame,tk.Label,tk.Canvas)) and not (isinstance(widget,tk.Canvas) and widget is not self.scroll_view):
            for ev in ("<MouseWheel>","<Button-4>","<Button-5>"):widget.bind(ev,self.wheel_inspector,add="+")
        for child in widget.winfo_children():self.bind_inspector_wheel(child)
    def _player_controls(self,parent,floating=False,own=False):
        header=tk.Frame(parent,bg=PANEL2)
        header.pack(side="top",fill="x")
        tk.Label(header,text="Trình phát",bg=PANEL2,fg=WHITE,font=FONTB,anchor="w").pack(side="left",padx=10)
        back=floating and not own
        self._button(header,"Gắn lại" if back else "Tách cửa sổ",self.dock_player if back else self.float_player).pack(side="right",padx=5,pady=2)
        eye=T.Btn(header,"Xem gốc",None,kind="soft",padx=8,pady=3,font=FONTS,icon="eye");eye.pack(side="right",padx=(0,2),pady=2)      # CapCut / CatCut: GIU chuot de xem hinh goc, tha ra ve hinh da chinh
        eye.bind("<ButtonPress-1>",lambda e:self.show_original(True),add="+");eye.bind("<ButtonRelease-1>",lambda e:self.show_original(False),add="+")
        tr=tk.Frame(parent,bg=PANEL);tr.pack(side="bottom",fill="x",padx=8,pady=(0,1))        # kieu CapCut: gio ben trai · nut phat o GIUA · ti le khung ben phai
        for c_ in (0,2):tr.grid_columnconfigure(c_,weight=1,uniform="side")
        times=tk.Frame(tr,bg=PANEL);times.grid(row=0,column=0,sticky="w")
        now=tk.Label(times,text="00:00.00",bg=PANEL,fg=MINT,font=FONTS);now.pack(side="left")
        total=tk.Label(times,text="/ 00:00.00",bg=PANEL,fg=MUTED,font=FONTS);total.pack(side="left",padx=(4,0))
        play=T.IconBtn(tr,"play",self.toggle_play,tip="Xem có tiếng · phím cách",kind="flat",size=24);play.grid(row=0,column=1)
        scale=tk.DoubleVar(parent,value=self.t) if floating else self.scale
        right=tk.Frame(tr,bg=PANEL);right.grid(row=0,column=2,sticky="e")
        ratio=T.Btn(right,core.ratio_label(self.p["size"])+"  ▾",None,kind="tog",padx=8,pady=1,font=FONTS)      # ti le khung hinh nhu CapCut: duoi trinh phat, ben phai
        ratio.configure(command=lambda b=ratio:self._ratio_popup(b))
        self.__dict__.setdefault("_ratio_btns",[]).append(ratio);ratio.pack(side="right")
        T.IconBtn(right,"camera",self.save_frame_dialog,tip="Lưu khung hình thành ảnh",kind="flat",size=22).pack(side="right",padx=(0,4))
        seek=SeekBar(parent,from_=0,to=1,variable=scale,command=self.scrub,height=13,thin=True);seek.pack(side="bottom",fill="x",padx=8)
        canvas=self._preview_canvas(parent);canvas.pack(fill="both",expand=True)
        return canvas,seek,play,now,total,scale

    def _preview_canvas(self,parent):
        """Khung hinh cua trinh phat, da gan san chuot / phim."""
        canvas=tk.Canvas(parent,bg=INPUT,highlightthickness=0,width=325,height=188,takefocus=True)
        for event,callback in (("<Configure>",self._player_resize),("<ButtonPress-1>",self.p_press),("<B1-Motion>",self.p_motion),("<Motion>",self.p_hover),("<ButtonRelease-1>",self.release),("<KeyPress>",self._global_key)):
            if "Button" in event or "Motion" in event:       # khung khong dang dung (nam sau cua so chup rieng): toa do cua no khac, bo qua
                callback=lambda e,c=canvas,f=callback:f(e) if c is self.preview else None
            canvas.bind(event,callback)
        return canvas

    def _use_player(self,controls,duration=None):
        self.preview,self.seek,self.play,self.tc_now,self.tc_total,self.scale=controls
        if duration is not None:
            self.seek.configure(to=duration)
            self.scale.set(self.t)
            self.tc_now.configure(text=self._tcfmt(self.t))
            self.tc_total.configure(text="/ "+self._tcfmt(duration))
            running=self.play_start is not None or self.play_token is not None
            self.play.set_icon("stop" if running else "play",tip="Dừng · phím cách" if running else "Xem có tiếng · phím cách")

    def _player_resize(self,event):
        if event.widget is not getattr(self,"preview",None):return
        pending=getattr(self,"_player_resize_after",None)
        if pending is not None:self.after_cancel(pending)
        def repaint():
            self._player_resize_after=None
            if self.preview.winfo_ismapped():self.draw()
        self._player_resize_after=self.after(75,repaint)

    def float_player(self,own=False):
        if self.player_window is not None:
            if own or self.player_window is not self.__dict__.get("own_win"):
                self.player_window.lift();return
            self.dock_player()                                  # dang o che do «cua so rieng tai cho»: bam «Tach cua so» thi ra cua so thuong
        length=float(self.seek.cget("to"))
        win=tk.Toplevel(self,bg=PANEL)
        win.withdraw()
        win.title("AutoStudio · Trình phát")
        if own:                                                 # khong vien, thuoc cua so chinh, nam dung cho trinh phat
            if sys.platform!="win32":win.transient(self.winfo_toplevel())      # Windows: transient + khong vien = Tk dung cua so CON cua man hinh (Cong cu cat khong chon duoc) -> dat «chu» o _own_style
            win.overrideredirect(True)
        else:
            win.minsize(440,270);win.resizable(True,True)
            width=max(480,min(960,self.winfo_screenwidth()-80))
            height=max(300,min(600,self.winfo_screenheight()-90))
            win.geometry(self.player_geometry or f"{width}x{height}")
        win.protocol("WM_DELETE_WINDOW",self.dock_player)
        try:
            if own:                                             # CHI co hinh video: Cong cu cat chon cua so nay la ra dung hinh, khong dinh thanh nut / vien den
                canvas=self._preview_canvas(win);canvas.pack(fill="both",expand=True)
                canvas.bind("<Button-3>",self._context_menu)
                if sys.platform=="darwin":canvas.bind("<Button-2>",self._context_menu)
                self.own_canvas=canvas
                controls=(canvas,)+tuple(self._home_controls[1:])          # nut phat / thanh tua van la cua khung trong app
            else:controls=self._player_controls(win,True)
        except Exception:
            win.destroy();raise
        self.player_window=win
        if own:
            self.own_win=win;self._own_geo=None
            self._home_controls[0].delete("all")                # phia sau cua so rieng de trong
        else:self.player_home.pack_forget();self.player_hint.pack(fill="both",expand=True)
        self._use_player(controls,length)
        win.deiconify();win.lift()
        if own:self._own_style(win)                             # khong gianh ban phim cua cua so chinh
        else:self.preview.focus_set()

    def dock_player(self):
        win=self.player_window
        if win is None:return
        length=float(self.seek.cget("to"))
        own=win is self.__dict__.get("own_win")
        if win.winfo_ismapped() and not own:self.player_geometry=win.geometry()
        self.player_window=None;self.own_win=None;self.own_canvas=None;self._own_geo=None
        self.player_hint.pack_forget();self.player_home.pack(fill="both",expand=True)
        self._use_player(self._home_controls,length)
        win.destroy()
        if self.winfo_ismapped() and not own:self.preview.focus_set()
        if own:
            try:self.draw()                                     # khung trong app luc nay trong: ve lai
            except tk.TclError:pass

    # ---- trinh phat la CUA SO RIENG nhung van nam dung cho (kieu CapCut): Cong cu cat o che do «cua so» chon duoc rieng no ----
    def toggle_own_player(self):
        self.set_own_player(not self.__dict__.get("own_player_on"))
        self.message.set("Đã bật: mở Công cụ cắt, chọn chế độ Cửa sổ rồi bấm vào hình video." if self.own_player_on else "Đã tắt chế độ chụp riêng hình video.")

    def set_own_player(self,on,save=True):
        self.own_player_on=bool(on)
        if save:self._save_pref("player_own_window",self.own_player_on)
        pending=self.__dict__.get("_own_after")
        if pending is not None:self.after_cancel(pending);self._own_after=None
        if not self.own_player_on:
            if self.__dict__.get("own_win") is not None:self.dock_player()
            return
        if self.player_window is not None and self.player_window is not self.__dict__.get("own_win"):self.dock_player()
        if not self.__dict__.get("_own_bound"):
            self._own_bound=True;main=self.winfo_toplevel()
            main.bind("<Configure>",lambda e:self._own_nudge() if e.widget is main else None,add="+")          # keo cua so app: theo ngay
            self.writer.bind("<Configure>",lambda e:self._own_nudge(),add="+")                                  # keo thanh chia
        self._own_poll()

    def _own_nudge(self):
        if not self.__dict__.get("own_player_on"):return
        try:self._own_sync()
        except tk.TclError:pass                                  # dang dong app

    def _own_poll(self):
        self._own_after=None
        if not self.__dict__.get("own_player_on"):return
        self._own_nudge()
        self._own_after=self.after(200,self._own_poll)           # doi tab / thu nho: kiem lai nhe nhang

    def _own_sync(self):
        """Dat cua so trinh phat trung khit cho cua no; khuat (doi tab, thu nho app, khung qua be) thi gan lai."""
        win=self.__dict__.get("own_win")
        if self.player_window is not None and self.player_window is not win:return        # dang «Tach cua so» binh thuong
        main=self.winfo_toplevel();area=self._home_controls[0]
        x,y,w,h=self._picture_rect(area)
        if not (self.winfo_viewable() and area.winfo_viewable() and main.state() not in ("iconic","withdrawn") and area.winfo_width()>=160 and area.winfo_height()>=90):
            if win is not None:self.dock_player()
            return
        if win is None:
            self.float_player(own=True);win=self.own_win
        geo="%dx%d+%d+%d"%(w,h,area.winfo_rootx()+x,area.winfo_rooty()+y)
        if geo!=self.__dict__.get("_own_geo"):
            win.geometry(geo);self._own_geo=geo

    def _own_style(self,win):
        """Windows: dat «chu» = cua so app (luon nam tren app, thu nho cung app, khong co nut rieng o thanh tac vu)
        va go co «cua so cong cu» ma Tk gan cho cua so khong vien, de Cong cu cat chon duoc."""
        if sys.platform!="win32":return
        try:
            import ctypes
            from ctypes import c_void_p,c_int
            win.update_idletasks()
            u=ctypes.WinDLL("user32")
            set_owner=getattr(u,"SetWindowLongPtrW",None) or ctypes.WinDLL("user32").SetWindowLongW
            set_owner.argtypes=[c_void_p,c_int,c_void_p];set_owner.restype=c_void_p
            hwnd=c_void_p(int(win.wm_frame(),16));main=c_void_p(int(self.winfo_toplevel().wm_frame(),16))
            set_owner(hwnd,-8,main)                                                  # GWLP_HWNDPARENT
            u.SetWindowLongW(hwnd,-20,u.GetWindowLongW(hwnd,-20)&~0x80)             # GWL_EXSTYLE, bo WS_EX_TOOLWINDOW
            u.SetActiveWindow(main)                                                  # thanh tieu de app khong bi mo di
        except Exception:pass

    def _player_page_unmap(self,event):
        # Khi sang tab khác thì gắn lại, không để cửa sổ video che tab mới.
        if event.widget is self and self.player_window is not None:
            self.dock_player()

    def show_preset_name(self):
        self.preset_caption.configure(text=self.fields["look"].get() or "KIỂU CHỮ")
    def toggle_more_looks(self):
        if self.tile_more.winfo_ismapped():
            self.tile_more.pack_forget();self.tile_toggle.configure(text="▾ Xem tất cả %d kiểu chữ"%len(core.LOOKS))
        else:
            self.tile_more.pack(fill="x",before=self.tile_toggle);self.tile_toggle.configure(text="▴ Thu gọn kiểu chữ")
            self.draw_tiles()
        try:self.fit_inspector()
        except Exception:pass
    def draw_tiles(self,only=None):
        current=self.fields["look"].get()
        for look,c in self.tiles:
            if only is not None and look!=only:continue
            c.delete("all")
            w=max(27,c.winfo_width());h=max(27,c.winfo_height())
            if look=="⊘":
                on=current==core.PLAIN_LOOK
                c.create_rectangle(1,1,w-1,h-1,fill=PANEL2,outline=MINT if on else T.BORDER_HI,width=2 if on else 1)
                c.create_text(w/2,h/2,text="⊘",fill=T.MUTED,font=(UI,13));continue
            fg,outline,bg,shadow=core.palette(look)
            edge=MINT if look==current else T.BORDER_HI
            if look==core.ROUND_WHITE_LOOK:T.rrect(c,1,1,w-1,h-1,7,fill=bg,outline=edge,width=2 if look==current else 1)
            else:c.create_rectangle(1,1,w-1,h-1,fill=bg or PANEL2,outline=edge,width=2 if look==current else 1)
            kwargs=dict(text="Aa",font=(UI,11,"bold"))           # moi kieu mot o «Aa» cung luoi (ke ca «Đen · nền trắng», nen bo goc)
            if shadow:c.create_text(w/2+1.4,h/2+1.4,fill="#080910",**kwargs)
            if outline:
                for dx,dy in ((-1,0),(1,0),(0,-1),(0,1)):
                    c.create_text(w/2+dx,h/2+dy,fill=outline,**kwargs)
            c.create_text(w/2,h/2,fill=fg,**kwargs)
    TXS_ROWS=(("stroke","Tô viền","#000000","outline_1080","Độ dày",0,16,.5),("bg","Phông nền","#000000","bg_round","Bo góc",0,100,1),
              ("glow","Rực sáng","#ffe066","glw","Cỡ",1,30,1),("shadow","Bóng","#000000","shd","Khoảng cách",0,20,.5))
    def _make_txs_box(self,basic,parent):
        """Bang chu kieu CatCut. Tab «Cơ bản» (basic): B I U · TT tt Tt · mau chu · gian chu / dong · uon cong · xoay.
        Tab «Hiệu ứng» (parent): Tô viền / Phông nền / Rực sáng / Bóng (moi cai bat tat + mau + co), Bong bóng, Lưu làm cài đặt sẵn."""
        self.txs_on={};self.txs_sw={};self.txs_vars={};self.style_btns={}
        def row(cap):
            r=tk.Frame(basic,bg=PANEL);r.pack(fill="x",pady=3)
            tk.Label(r,text=cap,bg=PANEL,fg=MUTED,anchor="w",width=11,font=FONTS).pack(side="left")
            return r
        def toggle(r,name,text,font_,cmd):
            b=self.style_btns[name]=T.Btn(r,text,cmd,kind="tog",padx=0,pady=4,font=font_,minwidth=32);b.pack(side="left",padx=(0,5))
        r=row("Kiểu chữ")
        for name,text,font_ in (("b","B",(UI,10,"bold")),("i","I",(UI,10,"italic")),("u","U",(UI,10,"underline"))):toggle(r,name,text,font_,lambda n=name:self.txs_style(n))
        r=row("Hoa / thường")
        for name,text,font_ in (("upper","TT",(UI,9,"bold")),("lower","tt",(UI,9)),("title","Tt",(UI,9))):toggle(r,name,text,font_,lambda n=name:self.txs_style("case",n))
        r=row("Màu chữ")
        self.txs_sw["fill"]=sw=tk.Label(r,text="  ",bg="#ffffff",width=4,cursor="hand2",relief="flat",highlightthickness=1,highlightbackground=FRAME);sw.pack(side="left")
        sw.bind("<Button-1>",lambda e:self.txs_color("fill"))
        r=tk.Frame(basic,bg=PANEL);r.pack(fill="x",pady=3)
        for sk,cap,lo,hi in (("ls","Giãn chữ",-10,60),("lh","Giãn dòng",0,120)):
            half=tk.Frame(r,bg=PANEL);half.pack(side="left",fill="x",expand=True)
            tk.Label(half,text=cap,bg=PANEL,fg=MUTED,anchor="w",font=FONTS).pack(side="left")
            v=self.txs_vars[sk]=tk.StringVar(self,value="0")
            edit_slider.GlossSlider(half,v,lo,hi,step=1,fmt="%g",default=0,live=lambda v_,k=sk:self.txs_num(k,v_),done=lambda k=sk:self.txs_num(k,None,final=True),box_only=True).pack(side="left",padx=(5,0))
        for sk,cap,fmt_,zero in (("curve","Uốn cong (chữ cong)","%g",0),("rot","Xoay","%g°",0)):
            v=self.txs_vars[sk]=tk.StringVar(self,value="0")
            edit_slider.GlossSlider(basic,v,-180,180,step=1,fmt=fmt_,zero=zero,default=0,live=lambda v_,k=sk:self.txs_num(k,v_),done=lambda k=sk:self.txs_num(k,None,final=True),width=100,label=cap).pack(fill="x",pady=(3,0))
        box=self.txs_box=tk.Frame(parent,bg=PANEL);box.pack(fill="x",pady=(8,0))
        for key,cap,dc,sk,scap,lo,hi,step in self.TXS_ROWS:
            r=tk.Frame(box,bg=PANEL);r.pack(fill="x",pady=(3,0))
            var=self.txs_on[key]=tk.BooleanVar(value=False)
            s_=Switch(r,cap,var,font=FONTS);s_.pack(side="left")
            for w_ in (s_.cv,s_.lb):w_.bind("<ButtonRelease-1>",lambda e,k=key:self.after(30,lambda:self.txs_toggle(k)),add="+")
            self.txs_sw[key]=sw=tk.Label(r,text="  ",bg=dc,width=3,cursor="hand2",highlightthickness=1,highlightbackground=FRAME);sw.pack(side="right")
            sw.bind("<Button-1>",lambda e,k=key:self.txs_color(k))
            v=self.txs_vars[sk]=tk.StringVar(self,value="0")
            edit_slider.GlossSlider(box,v,lo,hi,step=step,fmt="%g",default=lo,live=lambda v_,k=sk:self.txs_num(k,v_),done=lambda k=sk:self.txs_num(k,None,final=True),width=100,label=scap).pack(fill="x")
        bg_=tk.Frame(self.bub_box,bg=PANEL);bg_.pack(fill="x");self.bub_cells={}
        for k,(b,name) in enumerate((("","Không"),)+tuple((b,n) for b,n in core.BUBBLES)):
            cell=tk.Canvas(bg_,width=76,height=58,bg=PANEL2,highlightthickness=1,highlightbackground=FRAME,cursor="hand2",bd=0)
            cell.grid(row=k//3,column=k%3,padx=2,pady=2,sticky="nsew");cell.bind("<Button-1>",lambda e,b=b:self.txs_bubble(b));self.bub_cells[b]=cell
            cell.bind("<Configure>",lambda e,b=b,n=name:self._bubble_tile(b,n))
            bg_.columnconfigure(k%3,weight=1)
        r=tk.Frame(box,bg=PANEL);r.pack(fill="x",pady=(8,2))
        T.Btn(r,"Lưu làm cài đặt sẵn",self.save_text_preset,kind="tog",padx=8,pady=4,font=FONTS,icon="save").pack(side="left")
        self.my_presets=tk.Frame(box,bg=PANEL);self.my_presets.pack(fill="x")
        self._draw_my_presets()
    def _bubble_tile(self,b,name):
        """Ve hinh bong bong thu nho trong o (kieu CapCut): vien thuoc / hoi thoai / vuong / giay ghi chu."""
        c=self.bub_cells[b];w,h=max(c.winfo_width(),76),max(c.winfo_height(),58);c.delete("all")
        x0,x1,y0,y1=w/2-25,w/2+25,8,32
        if not b:
            c.create_oval(w/2-11,y0+1,w/2+11,y0+23,outline=MUTED,width=2);c.create_line(w/2-8,y0+20,w/2+8,y0+4,fill=MUTED,width=2)
        elif b=="pill":T.rrect(c,x0,y0,x1,y1,12,fill="#ffffff",outline="")
        elif b=="speech":T.rrect(c,x0,y0,x1,y1,7,fill="#ffffff",outline="");c.create_polygon(w/2-14,y1-1,w/2-2,y1-1,w/2-16,y1+8,fill="#ffffff",outline="")
        elif b=="note":c.create_rectangle(x0,y0,x1,y1,fill="#fff4a8",outline="")
        else:c.create_rectangle(x0,y0,x1,y1,fill="#ffffff",outline="")
        if b:c.create_text(w/2,(y0+y1)/2,text="Aa",fill="#111111",font=(UI,10,"bold"))
        c.create_text(w/2,h-9,text=name,fill=WHITE,font=(UI,8))
    def _txs_layers(self):
        ls=[l for l in (self._picked_texts() or ()) if l.get("kind")=="text"]
        o=self.current()
        if not ls and o is not None and o.get("kind")=="text" and self.sel and self.sel[0]=="layers":ls=[o]
        return ls
    def _txs_change(self,fn,final=True):
        ls=self._txs_layers()
        if not ls or self._export_lock():return
        if not self.__dict__.get("_txs_undo"):self.checkpoint();self._txs_undo=True
        for l in ls:
            x=dict(core.txs(l));fn(l,x)
            if x:l["txs"]=x
            else:l.pop("txs",None)
        self.draw()
        if final:self._txs_undo=False;self._paint_txs();self._autosave_soon()
    def _paint_txs(self):
        ls=self._txs_layers()
        if not ls:return
        l=ls[0];x=core.txs(l);fg,st,bg,sh=core.palette_of(l)
        self._filling=True
        try:
            self.txs_on["stroke"].set(bool(st));self.txs_on["bg"].set(bool(bg));self.txs_on["glow"].set(bool(x.get("glow")));self.txs_on["shadow"].set(bool(sh))
            col=lambda c,d:c if str(c or "").startswith("#") and len(str(c))==7 else d
            self.txs_sw["fill"].configure(bg=col(fg,"#ffffff"));self.txs_sw["stroke"].configure(bg=col(st,"#000000"));self.txs_sw["bg"].configure(bg=col(bg,"#000000"))
            self.txs_sw["glow"].configure(bg=col(x.get("glow"),"#ffe066"));self.txs_sw["shadow"].configure(bg=col(x.get("shc"),"#000000"))
            _,px=core.caption_outline(l,1080)
            self.txs_vars["outline_1080"].set("%g"%round(px,1));self.txs_vars["bg_round"].set("%g"%core.bg_round(l))
            self.txs_vars["glw"].set("%g"%float(x.get("glw",8)));self.txs_vars["shd"].set("%g"%float(x.get("shd",5)));self.txs_vars["rot"].set("%g"%float(x.get("rot",0)))
            S=core.text_style(l)
            for k_ in ("ls","lh","curve"):self.txs_vars[k_].set("%g"%S[k_])
            for name,b_ in self.__dict__.get("style_btns",{}).items():
                b_.configure(kind="tog_on" if (S[name] if len(name)==1 else S["case"]==name) else "tog")
            for b,cell in self.bub_cells.items():
                on=(x.get("bub") or "")==b
                cell.configure(highlightbackground=MINT if on else FRAME,highlightcolor=MINT if on else FRAME)
        except (tk.TclError,KeyError):pass
        finally:self._filling=False
    def txs_color(self,key):
        from tkinter import colorchooser
        ls=self._txs_layers()
        if not ls:return
        cur=self.txs_sw[key].cget("bg")
        got=colorchooser.askcolor(color=cur,parent=self,title="Chọn màu")
        if not got or not got[1]:return
        c=str(got[1]).lower()
        def fn(l,x):
            if key=="fill":x["fill"]=c
            elif key=="shadow":x["shc"]=c;x["shadow"]=True
            else:x[key]=c
        self._txs_change(fn)
    def txs_toggle(self,key):
        on=self.txs_on[key].get()
        dc=dict((k,d) for k,_,d,*_r in self.TXS_ROWS)[key]
        def fn(l,x):
            if key=="shadow":x["shadow"]=bool(on)
            elif key=="glow":
                if on:x["glow"]=x.get("glow") or dc
                else:x.pop("glow",None)
            else:
                x[key]=(self.txs_sw[key].cget("bg") or dc) if on else ""
                if key=="stroke" and on and float(l.get("outline_1080",0) or 0)<=0:l["outline_1080"]=3
        self._txs_change(fn)
    def txs_num(self,key,value,final=False):
        if self.__dict__.get("_filling"):return
        try:v=float(str(self.txs_vars[key].get() if value is None else value).replace(",",".").rstrip("°"))
        except ValueError:return
        def fn(l,x):
            if key=="outline_1080":l["outline_1080"]=round(v,2)
            elif key=="bg_round":l["bg_round"]=round(v)
            elif key in ("rot","ls","lh","curve"):
                if abs(v)<.5:x.pop(key,None)
                else:x[key]=round(v,1)
            else:x[key]=round(v,2)
        self._txs_change(fn,final=final)
    def txs_style(self,key,value=None):
        """Nút B / I / U và TT / tt / Tt: bấm để bật, bấm lại để tắt, áp cho mọi dòng chữ đang chọn."""
        ls=self._txs_layers()
        if not ls:self.message.set("Chọn một dòng chữ trước.");return
        now=core.text_style(ls[0])
        new=("" if now["case"]==value else value) if key=="case" else not now[key]
        def fn(l,x):
            if new:x[key]=new
            else:x.pop(key,None)
        self._txs_change(fn)
    def txs_bubble(self,b):
        def fn(l,x):
            if not b:x.pop("bub",None);return
            x["bub"]=b
            if not core.palette_of(l)[2]:x["bg"]="#ffffff" if b!="note" else "#fff4a8";x["fill"]=x.get("fill") or "#111111"
            l["bg_round"]={"pill":100,"speech":40,"square":0,"note":8}[b]
        self._txs_change(fn)
    def save_text_preset(self):
        import edit_catalog
        ls=self._txs_layers()
        if not ls:self.message.set("Chọn một dòng chữ trước.");return
        name=edit_ask.ask_text(self,"Lưu làm cài đặt sẵn","Tên kiểu chữ:",multiline=False) if hasattr(edit_ask,"ask_text") else None
        if not name:return
        items=[p for p in edit_catalog.load_presets() if p.get("name")!=name]+[edit_catalog.preset_from(ls[0],name)]
        edit_catalog.save_presets(items);self._draw_my_presets();self.message.set("Đã lưu kiểu chữ «%s»."%name)
    def _draw_my_presets(self):
        import edit_catalog
        box=self.__dict__.get("my_presets")
        if box is None:return
        for w_ in box.winfo_children():w_.destroy()
        items=edit_catalog.load_presets()
        if not items:return
        tk.Label(box,text="CỦA TÔI · chuột phải để xóa",bg=PANEL,fg=MUTED,anchor="w",font=(UI,8)).grid(row=0,column=0,columnspan=3,sticky="w")
        for k,p in enumerate(items):
            cell=tk.Label(box,text=p["name"][:16],bg=PANEL2,fg=WHITE,font=(UI,8),height=2,cursor="hand2",highlightthickness=1,highlightbackground=FRAME)
            cell.grid(row=1+k//3,column=k%3,padx=1,pady=1,sticky="nsew")
            cell.bind("<Button-1>",lambda e,p=p:self.use_text_preset(p))
            cell.bind("<Button-3>",lambda e,p=p:self.drop_text_preset(p))
        for c_ in range(3):box.columnconfigure(c_,weight=1)
    def use_text_preset(self,p):
        import edit_catalog
        ls=self._txs_layers()
        if not ls or self._export_lock():return
        self.checkpoint()
        for l in ls:edit_catalog.apply_preset(l,p)
        self.refresh();self._autosave_soon();self.message.set("Đã áp kiểu chữ «%s»."%p["name"])
    def drop_text_preset(self,p):
        import edit_catalog
        edit_catalog.save_presets([x for x in edit_catalog.load_presets() if x.get("name")!=p.get("name")]);self._draw_my_presets()
    def add_text_template(self,t):
        """Mau van ban (kieu CapCut «Mẫu văn bản»): chen dong chu co san kieu + hoat anh o vach phat."""
        if self._export_lock():return
        d=dict(text=t["text"],font=t.get("font","Be Vietnam Pro"),font_file="@"+t.get("font","Be Vietnam Pro"),look=t.get("look",core.PLAIN_LOOK),x=.5,y=.5,size=t.get("size",.08))
        for k in ("txs","anim_in","anim_loop","anim_out","bg_round"):
            if k in t:d[k]=copy.deepcopy(t[k])
        self.layer("text",d,length=5.)
        self.message.set("Đã thêm mẫu «%s». Sửa chữ ở bảng bên phải."%t["name"])
    def choose_preset(self,look):
        if self._export_lock():return "break"
        if look=="⊘":look=core.PLAIN_LOOK
        o=self.current()
        if not o or o.get("kind")!="text" or look not in core.LOOKS:return "break"
        if o.get("look")!=look or o.get("txs"):
            self.checkpoint()
            o["look"]=look;o.pop("txs",None)                 # chon kieu co san: bo tuy chinh rieng (nhu CapCut)
        self.fields["look"].set(look)
        self.inspect();self.draw()
        return "break"
    def preset_all(self):
        if self._export_lock():return
        o=self.current()
        if not o or o.get("kind")!="text":return
        look=o.get("look",core.LOOKS[0])
        changes=[x for x in self.p["layers"] if x["kind"]=="text" and (x.get("look")!=look or x.get("bg_round")!=o.get("bg_round") or x.get("txs")!=o.get("txs") or x.get("outline_1080")!=o.get("outline_1080"))]
        if not changes:return
        self.checkpoint()
        for x in changes:
            x["look"]=look
            if o.get("txs"):x["txs"]=copy.deepcopy(o["txs"])
            else:x.pop("txs",None)
            if "outline_1080" in o:x["outline_1080"]=o["outline_1080"]
            else:x.pop("outline_1080",None)
            if "bg_round" in o:x["bg_round"]=o["bg_round"]
            else:x.pop("bg_round",None)
        self.refresh()
        self.message.set(f"Đã áp kiểu {look} cho cả bài; giữ font, vị trí và thời lượng từng câu.")
    GRID_W,GRID_H=96,74
    def set_media_filter(self,key):
        self.media_filter=key
        for k,b in (self.__dict__.get("filter_btns") or {}).items():
            try:b.configure(fg=MINT if k==key else MUTED)
            except tk.TclError:pass
        self.media_stamp=None;self.draw_media()
    def _media_sort(self,k):
        self.media_sort=k;self.draw_media_grid()
    def _grid_items(self):
        f=self.__dict__.get("media_filter","all")
        out=[]
        import edit_catalog
        q=edit_catalog.fold(self.media_q.get()).strip() if self.__dict__.get("media_q") is not None else ""
        for g in ("clips","layers","audio"):
            if f not in ("all",g):continue
            for i,o in enumerate(self.p[g]):
                if o.get("gap"):continue
                name=Path(o["path"]).name if o.get("path") else str(o.get("text") or o.get("label") or "")
                if q and q not in edit_catalog.fold(name+" "+str(o.get("text",""))):continue
                out.append((g,i,o))
        sort=self.__dict__.get("media_sort","time")                # sap xep kieu CapCut: theo thu tu them (mac dinh) / ten / do dai
        if sort=="name":out.sort(key=lambda t:edit_catalog.fold(Path(t[2]["path"]).name if t[2].get("path") else str(t[2].get("text",""))))
        elif sort=="dur":out.sort(key=lambda t:-(core.amount(t[2]) if t[0]=="clips" else float(t[2].get("end",0))-float(t[2].get("start",0))))
        return out
    def draw_media_grid(self):
        """Luoi the kieu CatCut: hinh thu nho video / anh (tu kho timeline), bieu tuong cho tieng / chu / che mo, ten o duoi."""
        cv=self.__dict__.get("media_grid")
        if cv is None:return
        try:
            cv.delete("all");W=max(120,cv.winfo_width())
        except tk.TclError:return
        gw,gh=self.GRID_W,self.GRID_H;cols=max(1,int((W-4)//(gw+8)));self._grid_boxes=[];self._grid_photos=[]
        store=self._tl_store()
        try:                                                        # chi ve (va nap hinh) cac o dang thay: ban dung hang tram doan khong lam giat
            see_top=cv.canvasy(0);see_bottom=see_top+max(150,cv.winfo_height())
            see_top-=gh+24;see_bottom+=gh+24
            if not self.__dict__.get("_grid_hooked"):self._grid_hooked=True;cv.configure(yscrollcommand=self._grid_scrolled)
        except (tk.TclError,AttributeError,TypeError):see_top,see_bottom=-1e9,1e9
        for n,(g,i,o) in enumerate(self._grid_items()):
            x=4+(n%cols)*(gw+8);y=4+(n//cols)*(gh+24)
            if y+gh+24<see_top or y>see_bottom:
                self._grid_boxes.append(((x,y,x+gw,y+gh+18),"%s:%d"%(g,i)));continue
            sel=self.sel==(g,i)
            T.rrect(cv,x,y,x+gw,y+gh,6,fill=PANEL2,outline=MINT if sel else BORDER,width=2 if sel else 1)
            im=None
            if store is not None and o.get("path") and (g=="clips" or o.get("kind") in ("image","video")) and not o.get("shape"):
                pic=Path(o["path"]).suffix.lower() in core.PICTURE
                try:
                    if pic:im=store.thumb(o["path"],0,True)
                    elif hasattr(store,"strip_thumb"):im=store.strip_thumb(o["path"],o.get("in",0),lane="grid")
                    else:im=store.thumb(o["path"],o.get("in",0))
                except Exception:im=None
            if im is not None:
                thumb=ImageOps.fit(im.convert("RGB"),(gw-4,gh-4));round_=Image.new("L",thumb.size,0)
                ImageDraw.Draw(round_).rounded_rectangle((0,0,thumb.width-1,thumb.height-1),5,fill=255)      # bo goc anh thu nho cho dong bo voi o
                soft=Image.new("RGB",thumb.size,PANEL2);soft.paste(thumb,(0,0),round_)
                ph=ImageTk.PhotoImage(soft);self._grid_photos.append(ph)
                cv.create_image(x+2,y+2,image=ph,anchor="nw")
            else:
                icon={"audio":"♪","text":"T","blur":"◌","image":"▣","video":"▤"}.get(o.get("kind") if g!="clips" else "video","▶")
                if o.get("shape"):icon="◆"
                cv.create_text(x+gw/2,y+gh/2,text=icon,fill=MUTED,font=(UI,20,"bold"))
            if g=="clips":
                cv.create_text(x+gw-5,y+gh-5,text="%.1fs"%core.amount(o),anchor="se",fill="#ffffff",font=(UI,8))
            name=(o.get("text","").replace("\n"," ") if o.get("kind")=="text" else Path(o.get("path","Che mờ")).name) if g!="clips" else Path(o["path"]).name
            cv.create_text(x+gw/2,y+gh+9,text=name[:15],fill=WHITE if sel else MUTED,font=(UI,8))
            self._grid_boxes.append(((x,y,x+gw,y+gh+18),"%s:%d"%(g,i)))
        rows=(len(self._grid_boxes)+cols-1)//cols
        try:cv.configure(scrollregion=(0,0,W,max(10,rows*(gh+24)+6)))
        except tk.TclError:pass
    def _grid_scrolled(self,first,last):
        """Luoi tu lieu vua cuon: ve them cac o moi hien ra."""
        if first==self.__dict__.get("_grid_at"):return
        self._grid_at=first
        if not self.__dict__.get("_grid_wait"):
            self._grid_wait=True;self.after(60,self._grid_repaint)
    def _grid_repaint(self):
        self._grid_wait=False
        try:self.draw_media_grid()
        except tk.TclError:pass
    def _grid_click(self,e):
        try:x,y=self.media_grid.canvasx(e.x),self.media_grid.canvasy(e.y)
        except (tk.TclError,AttributeError):x,y=e.x,e.y
        for (a,b,c,d),iid in self.__dict__.get("_grid_boxes",()):
            if a<=x<=c and b<=y<=d:
                try:
                    if self.media_list.exists(iid):self.media_list.selection_set(iid);self.media_list.see(iid)
                except tk.TclError:pass
                self.choose_media();self.draw_media_grid();return
    def draw_media(self):
        axes=("clips","layers","audio")
        def title(group,o):
            if group=="clips":return "▶  "+Path(o["path"]).name
            if group=="audio":return "♪  "+Path(o["path"]).name
            if o["kind"]=="text":return "T  "+o["text"].replace("\n"," ")
            if o["kind"]=="image" and o.get("shape"):return "◆  "+edit_shapes.describe(o["shape"])
            if o["kind"]=="image":return "▣  "+Path(o["path"]).name
            if o["kind"]=="video":return "▤  "+Path(o["path"]).name
            return "◌  "+f"{o['start']:.1f}s → {o['end']:.1f}s"
        rows=tuple((f"{g}:{i}",title(g,o)[:28]) for g in axes for i,o in enumerate(self.p[g]) if not o.get("gap"))
        stamp=(rows,self.__dict__.get("media_filter","all"),self.sel)
        if stamp==self.media_stamp:return
        self.media_list.delete(*self.media_list.get_children())
        for iid,t in rows:self.media_list.insert("","end",iid=iid,text=t)
        self.media_stamp=stamp
        try:self.draw_media_grid()
        except Exception:pass
        self.media_hint.configure(text=f"{len(self.p['clips'])} nguồn · {len(self.p['layers'])+len(self.p['audio'])} lớp")
    def choose_media(self,event=None):
        choice=self.media_list.selection()
        if not choice:return
        g,i=choice[0].split(":");i=int(i)
        if i>=len(self.p[g]):return
        self.sel=(g,i);o=self.current()
        self.t=sum(core.amount(c) for c in self.p["clips"][:i]) if g=="clips" else o["start"]
        self.reveal_playhead();self.refresh()
    def ff(self):
        f=tools.find_ffmpeg(app_dir=getattr(self.app,"APP_DIR",None))
        if not f: raise ValueError("Chưa có FFmpeg. Vào Tải dữ liệu cần thiết để cài.")
        return f
    def checkpoint(self):
        self._group_selection=frozenset()
        self.undo.append(copy.deepcopy(self.p))
        import lowmem
        while len(self.undo)>lowmem.undo_depth(25):self.undo.pop(0)          # may RAM 4 GB khong CUDA: giu it buoc hon
        self.redo=[];self.dirty=True
    LOCK_MSG="🔒 Đang xuất video — bản dựng bị khóa, không sửa được (tránh kéo nhầm). Xem và tua vẫn được; bấm «Dừng xuất» nếu muốn sửa."
    def _note_jobs(self,text):
        """Doc dong tien do cua luc xuat de nho so lenh chay CUNG LUC («Xuất 40% · NVENC ×3 …»); cach cu (1 lenh) thi ve 1. Dong «Đã lưu…» cuoi cung noi ro so nay."""
        t=str(text)
        m=re.search(r"(?:NVENC|QSV|AMF|CPU)\s*×(\d+)",t)
        if m:self._export_jobs=int(m.group(1))
        elif t.startswith(("Đang xuất bằng","Đang thử")):self._export_jobs=1
    @staticmethod
    def jobs_text(enc,jobs):
        """«NVENC ×3» (chay song song) hoac «NVENC · 1 lệnh» (khong chia khoang)."""
        return f"{enc.upper()} ×{jobs}" if jobs>1 else f"{enc.upper()} · 1 lệnh"
    @staticmethod
    def fallback_text(fell):
        """Cac bo ma hoa (GPU) phai bo giua chung + ly do ngan: «GPU không dùng được: NVENC (card hết bộ nhớ)…». Rong neu khong co."""
        seen=[]
        for e,r in fell:
            t=f"{str(e).upper()} ({r})"
            if t not in seen:seen.append(t)
        return ("GPU không dùng được: "+"; ".join(seen)+" — lý do đã ghi vào SmartCutData\\edit_export_log.txt.") if seen else ""
    def _export_lock(self,say=True):
        """Đang xuất video: khóa MỌI thao tác sửa bản dựng (kéo / cắt / xóa / lật / thêm / hoàn tác / thuộc tính…) để không lỡ tay. Trả True = đang khóa, nơi gọi bỏ qua việc sửa. Chỉ xem và tua timeline là còn dùng được."""
        if not self.rendering:return False
        if say:
            self.message.set(self.LOCK_MSG);self._lock_until=time.time()+4.      # vai giay dau: dong tien trinh xuat khong de len cau bao khoa
        return True
    def _lock_ui(self):
        """Bat / tat khoa tren giao dien: nut Ap dung, bang Am luong, con tro timeline."""
        try:
            if self.rendering:
                self.apply_button.configure(state="disabled")
                m=getattr(self,"_mixer",None)
                if m is not None:
                    try:m.destroy()
                    except tk.TclError:pass
                    self._mixer=None
                self.timeline.configure(cursor="");self._hover_cur=""
            else:self.inspect()
        except tk.TclError:pass
    def undo_key(self,event=None):
        self.do_undo()
        return "break"
    def ctrl_z(self,event):
        """Ctrl+Z hoàn tác, Ctrl+Shift+Z làm lại (xét phím Shift thật, không xét chữ hoa do Caps Lock)."""
        return self.redo_key() if event.state&0x1 else self.undo_key()
    def copy_main_clips(self,event=None):
        keys=self._group_selection or ({self.sel} if self.sel else ())
        ids=sorted(i for lane,i in keys if lane=="clips" and 0<=i<len(self.p["clips"]) and not self.p["clips"][i].get("gap"))
        if not ids:
            self.message.set("Chọn một hoặc nhiều clip trên hàng Video để sao chép.")
            return "break"
        self._clip_clipboard=[copy.deepcopy(self.p["clips"][i]) for i in ids]
        self.message.set(f"Đã sao chép {len(ids)} clip Video. Đặt vạch phát rồi bấm Ctrl+V.")
        return "break"

    def copy_key(self,event=None):
        """Ctrl+C va Ctrl+Shift+C cung phim: xet phim Shift THAT (state & 1), khong xet chu hoa do Caps Lock."""
        return self.copy_attrs() if event is not None and event.state&0x1 else self.copy_main_clips(event)
    def paste_key(self,event=None):
        return self.paste_attrs() if event is not None and event.state&0x1 else self.paste_main_clips(event)
    def copy_attrs_key(self,event=None):
        if event is not None and event.state&0x1:return self.copy_attrs()
    def paste_attrs_key(self,event=None):
        if event is not None and event.state&0x1:return self.paste_attrs()
    def copy_attrs(self,event=None):
        """Ctrl+Shift+C: nho thuoc tinh (kieu, mau, toc do, am luong, hieu ung...) cua mot clip / lop de dan cho cai khac cung loai."""
        keys=self._group_selection or ({self.sel} if self.sel else ())
        if len(keys)!=1:
            self.message.set("Chọn đúng một clip hoặc lớp để sao chép thuộc tính (Ctrl+Shift+C).");return "break"
        group,i=next(iter(keys))
        try:snap=edit_attrs.copy_attrs(group,self.p[group][i])
        except (IndexError,KeyError,ValueError):snap=None
        if snap is None:
            self.message.set("Mục này không có thuộc tính để sao chép (khoảng trống hoặc loại không hỗ trợ).");return "break"
        self._attr_clipboard=snap
        self.message.set(f"Đã sao chép thuộc tính của {edit_attrs.describe(snap)}. Chọn clip / lớp cùng loại (hoặc cả cụm) rồi bấm Ctrl+Shift+V.")
        return "break"
    def paste_attrs(self,event=None):
        """Ctrl+Shift+V: dat thuoc tinh da chep len clip / lop dang chon (hoac ca cum chon), chi nhung muc CUNG LOAI; mot buoc hoan tac."""
        if self._export_lock():return "break"
        snap=getattr(self,"_attr_clipboard",None)
        if snap is None:
            self.message.set("Chưa sao chép thuộc tính: chọn một clip / lớp rồi bấm Ctrl+Shift+C.");return "break"
        keys=sorted(self._group_selection or ({self.sel} if self.sel else ()))
        if not keys:
            self.message.set("Chọn clip hoặc lớp cần dán thuộc tính.");return "break"
        items=[];locked=0
        for group,i in keys:
            if not 0<=i<len(self.p[group]):continue
            if self._locked((group,i),say=False):locked+=1;continue
            items.append((group,i,self.p[group][i]))
        changed,skipped=edit_attrs.paste_many(snap,items)
        extra=(f" Bỏ qua {skipped} mục không phải {edit_attrs.describe(snap)}." if skipped else "")+(f" {locked} mục ở hàng đang khóa không đổi." if locked else "")
        if not changed:
            self.message.set(("Không có gì thay đổi: thuộc tính đã giống nhau." if not skipped and not locked else "Không dán được.")+extra);return "break"
        self.checkpoint()
        W,H=core.SIZES[self.p["size"]]
        for group,i,new in changed:
            if new.get("kind")=="image" and new.get("shape"):new["path"]=edit_shapes.ready(new["shape"],*core.rect(new,W,H,False)[2:],H)      # hinh ve: PNG khop mau moi
            self.p[group][i]=new
        self._ctab=None
        self.refresh()
        self.message.set(f"Đã dán thuộc tính cho {len(changed)} mục.{extra} Ctrl+Z để hoàn tác.")
        return "break"

    def paste_main_clips(self,event=None):
        if self._export_lock() or core.lane_flag(self.p,0,"lock"):return "break"
        stash=getattr(self,"_clip_clipboard",())
        try:
            clips,i=TLm.paste_main_clips(self.p["clips"],stash,self.t,self.snap_main,self.p.get("fps",30))
        except ValueError as e:
            self.message.set(str(e));return "break"
        self.checkpoint();self.p["clips"][:]=clips;self._ctab=None
        self._group_selection=frozenset();self.sel=("clips",i)
        self.refresh()
        self.message.set(f"Đã dán {len(stash)} clip. Giọng và phụ đề giữ nguyên mốc. Ctrl+Z để hoàn tác.")
        return "break"

    def delete_key(self,event=None):
        self.remove()
        return "break"
    def do_undo(self):
        if self._export_lock():return
        if self.undo:
            self.redo.append(copy.deepcopy(self.p))
            self.p=self.undo.pop();self.sel=None;self._group_selection=frozenset();self._multi=None;self.dirty=True
            self.res.set(self.p["size"]);self.fps.set(str(self.p["fps"]));self.refresh()
            self.message.set("Đã hoàn tác lần chỉnh gần nhất.")
        else:self.message.set("Không còn gì để hoàn tác.")
    def redo_key(self,event=None):
        self.do_redo()
        return "break"
    def do_redo(self):
        if self._export_lock():return
        if self.redo:
            self.undo.append(copy.deepcopy(self.p))
            self.p=self.redo.pop();self.sel=None;self._group_selection=frozenset();self._multi=None;self.dirty=True
            self.res.set(self.p["size"]);self.fps.set(str(self.p["fps"]));self.refresh()
            self.message.set("Đã làm lại.")
        else:self.message.set("Không còn gì để làm lại.")
    def set_canvas(self,e=None):
        if self._export_lock():
            self.res.set(self.p["size"]);self.fps.set(str(self.p["fps"]));return      # tra o chon ve gia tri cu
        self.checkpoint();self.p.update(size=self.res.get(),fps=int(self.fps.get()));self.refresh()
    def ask_paths(self,title,exts,multiple=False):
        opts=dict(parent=self,title=title,filetypes=[("Tệp hỗ trợ"," ".join("*"+s for s in sorted(exts))),("Tất cả","*.*")])
        return filedialog.askopenfilenames(**opts) if multiple else filedialog.askopenfilename(**opts)
    def add_video(self):
        if self._export_lock():return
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
    def layer(self,kind,record,length=None):
        if self._export_lock():return
        end=max(self.t+.2,core.base_length(self.p)) if length is None else self.t+length
        self.checkpoint();self.p["layers"].append(dict(kind=kind,start=self.t,end=end,**record))
        self.sel=("layers",len(self.p["layers"])-1);self.refresh()
    def add_image(self):
        if self._export_lock():return
        paths=self.ask_paths("Chọn ảnh, logo, nhãn dán hoặc video chồng (chọn nhiều tệp cùng lúc được)",core.LAYER_PICTURE|core.VIDEO,True)
        if paths:self.add_overlays(paths)
    def add_video_overlay(self):
        if self._export_lock():return
        paths=self.ask_paths("Chọn video chồng lên video chính (hình trong hình)",core.VIDEO,True)
        if paths:self.add_overlays(paths)
    def _video_layer(self,path,info):
        W,H=core.SIZES[self.p["size"]];sw,sh=info["size"];asp=max(.1,sw/sh)
        wf=.34;hf=wf*W/asp/H
        if hf>.6:hf=.6;wf=hf*asp*H/W
        st=self.t;total=core.length(self.p);dur=info["dur"] or 3.
        en=st+dur
        if total>st+.3:en=min(en,total)
        return dict(kind="video",path=str(path),start=st,end=max(en,st+.3),x=.8,y=.22,w=round(wf,3),h=round(hf,3),**{"in":0.},max=dur,audio=bool(info["audio"]),gain=0.)
    def add_overlays(self,paths):
        """Them anh / nhan dan / video chong len video chinh. Chon nhieu tep thi tat ca vao cung mot cho (keo / doi kich co tung lop sau)."""
        if self._export_lock():return
        import edit_stickers as E
        new=[];ff=None
        try:
            for path in paths:
                if Path(path).suffix.lower() in core.VIDEO:
                    ff=ff or self.ff();info=core.probe(ff,path)
                    if not info["size"]:raise ValueError("Không đọc được video: "+Path(path).name)
                    new.append(self._video_layer(path,info))
                else:
                    with Image.open(path) as im:im.verify()
                    new.append(dict(kind="image",path=E.ready(path),start=self.t,end=max(self.t+.2,core.base_length(self.p)),x=.85,y=.16,w=.23,h=.23))
        except Exception as e:return self.err(e)
        if not new:return
        self.checkpoint();self.p["layers"].extend(new);self.sel=("layers",len(self.p["layers"])-1);self.refresh()
        self.message.set(f"Đã thêm {len(new)} lớp chồng. Kéo trong khung xem để đổi chỗ, kéo ô xanh để đổi kích thước; video chồng mặc định tắt tiếng (chỉnh Âm lượng nếu cần).")
    def open_stickers(self):
        import edit_sticker_ui
        w=getattr(self,"_sticker_panel",None)
        if w is not None:
            try:
                if w.winfo_exists():w.deiconify();w.lift();return
            except Exception:pass
        self._sticker_panel=edit_sticker_ui.StickerPanel(self)
    def add_sticker(self,src,mult=1.,anim=None,dur=3.5,x=None,y=None,start=None):
        """src: ma nhan dan dung san hoac duong dan anh/GIF. Them thanh lop anh tai vach phat, kem hieu ung."""
        if self._export_lock():return
        import edit_stickers as E
        path=str(E.path(src)) if src in E.ids() else E.ready(src)
        asp=max(.05,E.aspect(path))
        w0,h0=core.SIZES[self.p["size"]];m=min(w0,h0)
        tw=m*(.62 if asp>2.4 else .5 if asp>1.5 else .34 if asp>1.1 else .25)*mult
        wf=core.clamp(tw/w0,.03,1);hf=core.clamp(tw/asp/h0,.03,1)
        n=sum(1 for l in self.p["layers"] if l["kind"]=="image")
        st=self.t if start is None else start;total=core.length(self.p)
        en=st+dur if total<=0 else min(total,st+dur)
        if en-st<.3:st=max(0,en-dur);en=max(en,st+.3)
        rec=dict(kind="image",path=path,start=st,end=en,x=x if x is not None else .5+(n%5)*.03,y=y if y is not None else .4+(n%5)*.03,w=wf,h=hf)
        for k,v in (anim or {}).items():
            if v and v!="Không":rec[k]=v
        self.checkpoint();self.p["layers"].append(rec)
        self.sel=("layers",len(self.p["layers"])-1);self.refresh()
        self.message.set("Đã thêm nhãn dán — kéo trong khung xem để đổi chỗ, chọn lớp để đổi hiệu ứng.")
    def add_subscribe_combo(self,dur=4.):
        """Cum Like -> Dang ky -> Chuong o goc duoi trai, moi cai vao cach nhau 0,35 giay."""
        if self._export_lock():return
        steps=(("sub_like",.17,.70,0.,"Trượt từ trái","Không",.75),("sub_dangky",.19,.82,.35,"Bật nảy","Không",.75),("sub_bell",.34,.82,.7,"Bật nảy","Lắc lư",.6))
        self.checkpoint()
        keep=self.undo[:]
        for sid,x,y,delay,a_in,a_loop,mult in steps:
            self.add_sticker(sid,mult,dict(anim_in=a_in,anim_loop=a_loop,anim_out="Mờ dần"),max(1.5,dur-delay),x=x,y=y,start=self.t+delay)
        self.undo=keep
    def add_text(self):
        if self._export_lock():return
        s=edit_ask.ask_text(self,"Chữ mới","Nhập chữ cần hiển thị:",multiline=True)
        if s:self.layer("text",dict(text=s,font="Be Vietnam Pro",font_file="@Be Vietnam Pro",look=core.PLAIN_LOOK,x=.5,y=.86,size=.06),length=5.)   # chu moi la chu NGUYEN (khong vien / bong / nen), chon kieu o bang thuoc tinh; mac dinh 5 giay nhu CapCut; keo mep phai de keo dai
    def add_shape(self,shape_id="rect"):
        """Them hinh ve 2D (chu nhat, elip, mui ten...) tai vach phat: lop anh co khoa `shape`, chinh mau / vien / co gian trong bang thuoc tinh."""
        if self._export_lock():return
        shape=edit_shapes.new(shape_id)
        W,H=core.SIZES[self.p["size"]];m=min(W,H)
        wh={"rect":(.5,.32),"round":(.5,.32),"ellipse":(.46,.32),"triangle":(.36,.32),"star":(.32,.32),"arrow_r":(.5,.22),"arrow_l":(.5,.22),
            "arrow_u":(.2,.4),"arrow_d":(.2,.4),"line":(.5,.012*H/m),"heart":(.34,.32),"bubble":(.46,.34),"cloud":(.46,.3),"hexagon":(.4,.34),"pentagon":(.36,.34),
            "diamond":(.34,.38),"plus":(.28,.28),"bolt":(.24,.4),"check":(.3,.26),"ring":(.34,.34),"moon":(.3,.34),"star6":(.34,.34)}[shape_id]
        wf=core.clamp(m*wh[0]/W,.02,1);hf=core.clamp(m*wh[1]/H,.02,1)
        ww,hh=core.rect(dict(w=wf,h=hf),W,H,False)[2:]
        n=sum(1 for l in self.p["layers"] if l["kind"]=="image")
        st=self.t;total=core.length(self.p);dur=5.
        en=st+dur if total<=0 else min(total,st+dur)
        if en-st<.3:st=max(0,en-dur);en=max(en,st+.3)
        rec=dict(kind="image",path=edit_shapes.ready(shape,ww,hh,H),shape=shape,start=st,end=en,x=.5+(n%5)*.03,y=.45+(n%5)*.03,w=wf,h=hf)
        self.checkpoint();self.p["layers"].append(rec)
        self.sel=("layers",len(self.p["layers"])-1);self.refresh()
        self.message.set("Đã thêm hình vẽ — kéo trong khung xem để đổi chỗ / co giãn, đổi màu và viền ở bảng thuộc tính.")
    # ---- but ve tay: keo chuot tren khung xem -> mot lop net ve (hinh `free`), moi net mot lop, Ctrl+Z bo tung net
    def start_pen(self):
        if self._export_lock():return
        self.pen=True;self._pen_pts=None
        try:self.penbar.pack(fill="x",padx=9,pady=(0,2),before=self.dock)
        except tk.TclError:self.penbar.pack(fill="x",padx=9,pady=(0,2))
        try:self.preview.configure(cursor="pencil")
        except tk.TclError:pass
        self.message.set("Vẽ tay: kéo chuột trên khung xem để vẽ, thả chuột là xong một nét (mỗi nét là một lớp, Ctrl+Z để bỏ). Bấm «Xong» hoặc Esc để thoát chế độ vẽ.")
    def stop_pen(self):
        self.pen=False;self._pen_pts=None
        self.penbar.pack_forget()
        try:self.preview.delete("pen");self.preview.configure(cursor="")
        except tk.TclError:pass
        self._preview_hover=""
        self.message.set("Đã thoát chế độ vẽ tay. Bấm vào nét để chọn, kéo để đổi chỗ, chỉnh màu / độ dày ở bảng thuộc tính.")
    def _pen_style(self):
        """(mau hex, do day %) dang chon o thanh but; sai thi dung mac dinh."""
        try:col=edit_shapes.color(self.pen_color.get()) or edit_shapes.COLORS[0][1]
        except ValueError:col=edit_shapes.COLORS[0][1]
        try:lw=min(max(float(str(self.pen_lw.get()).replace(",",".")),.1),edit_shapes.LW_MAX)
        except ValueError:lw=.8
        return col,lw
    def _pen_xy(self,e):
        gx,gy,gw,gh=self.geom()
        return (e.x-gx)/gw,(e.y-gy)/gh
    def _pen_press(self,e):
        if self._export_lock():return
        self._pen_pts=[self._pen_xy(e)]
        try:self.preview.delete("pen")
        except tk.TclError:pass
    def _pen_motion(self,e):
        pts=self._pen_pts
        if not pts:return
        gx,gy,gw,gh=self.geom();x,y=self._pen_xy(e);px,py=pts[-1]
        if abs(x-px)*gw<1.5 and abs(y-py)*gh<1.5:return
        pts.append((x,y))
        col,lw=self._pen_style()
        try:self.preview.create_line(gx+px*gw,gy+py*gh,gx+x*gw,gy+y*gh,fill=col,width=max(1,lw/100*gh),capstyle="round",tags="pen")
        except tk.TclError:pass
    def _pen_release(self,e):
        pts=self._pen_pts;self._pen_pts=None
        try:self.preview.delete("pen")
        except tk.TclError:pass
        if not pts:return
        if len(pts)==1 or max(abs(pts[0][0]-pts[-1][0]),abs(pts[0][1]-pts[-1][1]))<1e-6 and len(pts)<3:pts=pts+[pts[0]]       # cham mot cai: dau cham tron
        try:self.add_pen_stroke(pts)
        except ValueError as ex:self.message.set(str(ex))
        except Exception as ex:self.err(ex)
    def add_pen_stroke(self,pts):
        """pts = cac diem (phan so khung 0..1): them mot lop net ve tay tai vach phat."""
        if self._export_lock():return
        col,lw=self._pen_style();W,H=core.SIZES[self.p["size"]]
        shape,geom=edit_shapes.fit_stroke(pts,W,H,col,lw)
        ww,hh=core.rect(dict(w=geom["w"],h=geom["h"]),W,H,False)[2:]
        total=core.length(self.p);st=self.t;dur=5.
        en=st+dur if total<=0 else min(total,st+dur)
        if en-st<.3:st=max(0,en-dur);en=max(en,st+.3)
        rec=dict(kind="image",path=edit_shapes.ready(shape,ww,hh,H),shape=shape,start=st,end=en,x=geom["x"],y=geom["y"],w=geom["w"],h=geom["h"])
        self.checkpoint();self.p["layers"].append(rec)
        self.sel=("layers",len(self.p["layers"])-1);self.refresh()
    def add_blur(self):
        self.layer("blur",dict(x=core.SUB_X,y=core.SUB_Y,w=.85,h=.12,strength=16))
    def add_audio(self):
        if self._export_lock():return
        p=self.ask_paths("Chọn giọng hoặc nhạc",{".wav",".mp3",".aac",".m4a",".flac",".ogg"})
        if p:
            try:self.import_tts(p,start=self.t)
            except Exception as e:self.err(e)
    # ---- gui giong / canh tu tab khac sang Edit: lan thu hai la BAN DUNG MOI (ban cu duoc luu tu dong), khong noi / chong len ban dau; nut xoa ca ban dung
    def has_content(self):
        return bool(self.p["clips"] or self.p["audio"] or self.p["layers"])
    def _voices(self):
        return [a for a in self.p["audio"] if a.get("role")=="voice"]
    def _subs(self):
        return [l for l in self.p["layers"] if core.is_sub_line(l)]
    def _backup_project(self):
        """Luu ban dung dang mo vao ~/AutoStudioData/edit_backups truoc khi thay bang ban moi (giu 12 ban gan nhat). Tra ve duong dan, hoac None neu khong luu duoc."""
        if not self.has_content():return None
        try:
            import appinfo
            folder=Path(os.path.expanduser("~"))/appinfo.DATA_DIR/"edit_backups";folder.mkdir(parents=True,exist_ok=True)
            target=folder/time.strftime("Ban-dung-truoc-%Y%m%d-%H%M%S.autoedit.json")
            tmp=target.with_suffix(".tmp");tmp.write_text(json.dumps(self._doc(),ensure_ascii=False),encoding="utf-8");os.replace(tmp,target)
            for old in sorted(folder.glob("Ban-dung-truoc-*.autoedit.json"))[:-12]:
                try:old.unlink()
                except OSError:pass
            return target
        except Exception:return None
    def _reset_data(self):
        """Xoa het clip / giong / lop nhung giu khung hinh va FPS dang chon (khong tao diem hoan tac: noi goi lam)."""
        self.suggestions=[];self.suggest_source=None;self.frame_key=None;self.frame=None
        self.p={"clips":[],"audio":[],"layers":[],"size":self.p["size"],"fps":self.p["fps"],"source_gain":.25}
        self.sel=None;self.t=0.;self.tzoom=1.;self.tleft=0.;self.tvy=0
    def clear_project(self):
        """«✕ Xóa bản dựng»: bỏ hết bản dựng đang mở để làm bản mới (hỏi trước; Ctrl+Z lấy lại được). Không xóa file video / giọng / ảnh nào trên ổ đĩa."""
        if self._export_lock():return
        if self._busy_msg():return
        if not self.has_content():return self.message.set("Bản dựng đang trống.")
        p=self.p
        if not messagebox.askyesno("Xóa bản dựng",f"Xóa TOÀN BỘ bản dựng đang mở?\n\n{len(p['clips'])} clip hình, {len(p['audio'])} lớp tiếng, {len(p['layers'])} lớp chữ / ảnh / che mờ.\n\nVideo, giọng và ảnh gốc trên ổ đĩa KHÔNG bị xóa. Lỡ tay thì bấm Hoàn tác (Ctrl+Z) để lấy lại.",parent=self):return
        self.on_hide();self.checkpoint();self._reset_data();self.src_path=None;self.dirty=False
        self.res.set(self.p["size"]);self.fps.set(str(self.p["fps"]));self.refresh();self._auto_zoom()
        self.message.set("Đã xóa bản dựng. Bấm Hoàn tác (Ctrl+Z) nếu muốn lấy lại.")
    def import_tts(self,path,cues=None,source_gain=None,start=0,gain=1.,voice_rate=None):
        """Them giong (+ phu de) vao Edit. Lan dau: dat vao ban dung dang co (vd da them video). Da co giong / phu de tu lan truoc thi lan nay la GIONG MOI:
        bo giong + phu de cu (luu ban cu tu dong, Ctrl+Z lay lai), giu video va cac lop khac - khong noi tiep, khong chong len nhau o giay 0."""
        if self.rendering:raise ValueError("Đang xuất video — bản dựng bị khóa. Chờ xuất xong (hoặc bấm Dừng xuất) rồi gửi giọng sang.")
        info=core.probe(self.ff(),path)
        if not info["audio"] or not info["dur"]:raise ValueError("Không đọc được file giọng.")
        fresh=bool(self._voices() or self._subs());bak=self._backup_project() if fresh else None
        self.checkpoint()
        if fresh:
            self.p["audio"]=[a for a in self.p["audio"] if a.get("role")!="voice"];self.p["layers"]=[l for l in self.p["layers"] if not core.is_sub_line(l)]
        if source_gain is not None:self.p["source_gain"]=core.clamp(source_gain,0,core.VOICE_GAIN_MAX)
        self.p["audio"].append(dict(kind="audio",path=path,start=start,end=start+info["dur"],raw=info["dur"],gain=core.clamp(gain,0,core.VOICE_GAIN_MAX),speed=1.,pitch=False,role="voice",label=Path(path).name,**({"tts_rate":core.baked_voice_rate({"tts_rate":voice_rate})} if voice_rate is not None else {})))
        self.sel=("audio",len(self.p["audio"])-1)
        if cues:self.cue_layers(cues)
        self.refresh()
        self.message.set(("Giọng mới thay giọng + phụ đề cũ (giữ video)"+(f"; bản cũ đã lưu ở {bak}" if bak else "")+". Ctrl+Z để lấy lại." if fresh else "Đã thêm giọng"+(" và phụ đề" if cues else "")+"; chọn clip video nếu chưa có hình."))
        return True
    def add_clone_voice(self):
        """＋ Them giong ★ clone ngay o tab «Đọc» (dung hop thoai cua tab Trinh doc van ban), them xong thi chon luon giong do."""
        fn=getattr(self.app,"add_clone_voice",None)
        if fn is None:self.message.set("Bản này chưa thêm được giọng clone từ Edit.");return
        try:name=fn()
        except Exception as e:self.message.set(str(e)[:200]);return
        self._tts_voices()
        if name:
            want="★ "+name
            vals=tuple(self.tts_combo.cget("values"))
            if want in vals:self.tts_voice.set(want)
            self.message.set("Đã thêm giọng clone «%s» và chọn làm giọng đọc."%name)
    def _make_voice_grid(self,parent):
        import edit_catalog
        box=self.voice_grid_box=tk.Frame(parent,bg=PANEL);box.pack(fill="x",pady=(2,4))
        self.voice_cat=edit_catalog.VOICE_CATS[0];self.voice_query=tk.StringVar(self,value="")
        chips=self.voice_chips=tk.Frame(box,bg=PANEL);chips.pack(fill="x")
        self.voice_chip_labels={}
        for k,c in enumerate(edit_catalog.VOICE_CATS):
            lb=tk.Label(chips,text=c,bg=PANEL2,fg=MUTED,font=(UI,8),padx=6,pady=2,cursor="hand2")
            lb.grid(row=k//4,column=k%4,padx=1,pady=1,sticky="ew");lb.bind("<Button-1>",lambda e,c=c:self._voice_set_cat(c))
            self.voice_chip_labels[c]=lb
        for c_ in range(4):chips.columnconfigure(c_,weight=1)
        sr=tk.Frame(box,bg=PANEL2,highlightthickness=1,highlightbackground=FRAME);sr.pack(fill="x",pady=(4,4))
        tk.Label(sr,text="⌕",bg=PANEL2,fg=MUTED,font=(UI,10)).pack(side="left",padx=(6,2))
        tk.Entry(sr,textvariable=self.voice_query,bg=PANEL2,fg=WHITE,insertbackground=WHITE,relief="flat",bd=0,font=FONTS).pack(side="left",fill="x",expand=True,ipady=3)
        self.voice_query.trace_add("write",lambda *a:self.after_idle(self.draw_voice_grid))
        self.voice_pick=tk.Label(box,text="",bg=PANEL,fg=WHITE,font=FONTS,anchor="w");self.voice_pick.pack(fill="x",pady=(0,3))
        lf=tk.Frame(box,bg=PANEL);lf.pack(fill="x")
        cv=self.voice_canvas=tk.Canvas(lf,bg=PANEL,highlightthickness=0,bd=0,height=self.VOICE_H)
        sc=T.RoundScroll(lf,command=cv.yview);cv.configure(yscrollcommand=sc.set)
        sc.configure(height=self.VOICE_H)
        sc.pack(side="right",fill="y");cv.pack(side="left",fill="both",expand=True)
        self.voice_tiles=tk.Frame(cv,bg=PANEL);win=cv.create_window(0,0,window=self.voice_tiles,anchor="nw")
        self.voice_tiles.bind("<Configure>",lambda e:cv.configure(scrollregion=cv.bbox("all")))
        cv.bind("<Configure>",lambda e:cv.itemconfigure(win,width=e.width))
        def wheel(e):
            cv.yview_scroll(-1 if (getattr(e,"delta",0)>0 or getattr(e,"num",0)==4) else 1,"units");return "break"
        self._voice_wheel=wheel
        edit_dragscroll.area(cv)
        for ev in ("<MouseWheel>","<Button-4>","<Button-5>"):cv.bind(ev,wheel)
        self.voice_count=tk.Label(box,text="",bg=PANEL,fg=MUTED,font=(UI,8),anchor="w");self.voice_count.pack(fill="x")
        self.voice_cells={};self._voice_all=None
        self.tts_voice.trace_add("write",lambda *a:self._paint_voice_grid())
    VOICE_SHOW=150
    VOICE_COLS=3
    VOICE_H=330                    # chieu cao khung cuon cua luoi giong
    VOICE_TILE_H=76
    def _fit_voice_grid(self):
        """Luoi giong cao dung bang cho con trong cua bang thuoc tinh (2..5 hang o, khong cat nua o), khong phai cuon ca bang moi thay."""
        try:
            step=self.VOICE_TILE_H+4;self.update_idletasks()
            inner=self.voice_canvas
            while inner is not None and inner.master is not self.scroll_view:inner=inner.master
            used=self.voice_canvas.winfo_rooty()-inner.winfo_rooty() if inner is not None else 190
            rows=max(2,min(5,(self.scroll_view.winfo_height()-used-2)//step))
            h=rows*step
            if int(self.voice_canvas.cget("height"))!=h:self.voice_canvas.configure(height=h)
        except (tk.TclError,AttributeError):pass
    def _voice_name(self,v):
        import edit_catalog
        return edit_catalog.voice_info(v)[1] if v and v!=TTS_AUTO else "ở tab Lồng tiếng"
    def _voice_set_cat(self,c):
        self.voice_cat=c;self.draw_voice_grid()
    def _voice_fav(self,v):
        import edit_catalog
        on=edit_catalog.toggle_fav("voice",v)
        self.say(("Đã thêm giọng vào Yêu thích." if on else "Đã bỏ giọng khỏi Yêu thích."));self.draw_voice_grid()
    def draw_voice_grid(self):
        """Ve luoi giong kieu CapCut: o = vong tron dai dien + ten + nguon; bam = chon giong doc, chuot phai = ★ yeu thich. Toi da 150 o (go de tim them)."""
        import edit_catalog
        grid=self.__dict__.get("voice_tiles")
        if grid is None:return
        if self._voice_all is None:
            try:self._voice_all=tuple(getattr(self.app,"tts_voice_choices",lambda:[TTS_AUTO])()) or (TTS_AUTO,)
            except Exception:self._voice_all=(TTS_AUTO,)
            try:self.tts_combo.configure(values=self._voice_all)
            except tk.TclError:pass
        for c,lb in self.voice_chip_labels.items():
            on=c==self.voice_cat
            try:lb.configure(bg=MINT if on else PANEL2,fg="#0b0f14" if on else MUTED)
            except tk.TclError:pass
        for w_ in grid.winfo_children():w_.destroy()
        self.voice_cells={}
        favs=self._voice_favs=edit_catalog.load_favs().get("voice",[])
        rows=edit_catalog.voices(self._voice_all,self.voice_cat,self.voice_query.get(),favs,keep_first=(TTS_AUTO,))
        for i,v in enumerate(rows[:self.VOICE_SHOW]):
            cell=tk.Canvas(grid,width=60,height=self.VOICE_TILE_H,bg=PANEL,highlightthickness=0,bd=0,cursor="hand2")
            cell.grid(row=i//self.VOICE_COLS,column=i%self.VOICE_COLS,padx=2,pady=2,sticky="ew")
            cell.bind("<Button-1>",lambda e,v=v:self._voice_click(v))
            if v!=TTS_AUTO:
                cell.bind("<Button-3>",lambda e,v=v:self._voice_fav(v));cell.bind("<Button-2>",lambda e,v=v:self._voice_fav(v))
            cell.bind("<Configure>",lambda e,v=v:self._draw_voice_tile(v))
            for ev in ("<MouseWheel>","<Button-4>","<Button-5>"):cell.bind(ev,self._voice_wheel)
            self.voice_cells[v]=cell;self._draw_voice_tile(v)
        for c_ in range(self.VOICE_COLS):grid.columnconfigure(c_,weight=1,uniform="voice")
        n=len(rows)
        self.voice_count.configure(text=("%d giọng · chuột phải = ★ yêu thích"%n)+(" · hiện %d, gõ để tìm thêm"%self.VOICE_SHOW if n>self.VOICE_SHOW else ""))
        try:self.voice_canvas.yview_moveto(0)
        except tk.TclError:pass
        self._paint_voice_grid()
    def _draw_voice_tile(self,v):
        import edit_catalog,vieneu_voices
        cell=self.__dict__.get("voice_cells",{}).get(v)
        if cell is None:return
        try:
            cell.delete("all")
            w=cell.winfo_width()
            if w<=1:w=88
            h=self.VOICE_TILE_H;on=v==self.tts_voice.get()
            T.rrect(cell,1,1,w-2,h-2,8,fill=T.mix(PANEL2,"#ffffff",.07) if on else PANEL2,outline=MINT if on else PANEL2,width=2 if on else 1)
            if v==TTS_AUTO:src,name,tag,letter,color="","Tab Lồng tiếng","mặc định","♪","#5b6272"
            else:
                src,name,lang=edit_catalog.voice_info(v)
                tag={"★ Clone":"clone","VieNeu":"offline","CapCut":"CapCut","Microsoft":"Microsoft","Chatterbox":"Chatterbox"}.get(src,src)
                if lang and not lang.lower().startswith("vi"):tag+=" · "+lang.split("-")[0].upper()
                letter=next((ch for ch in name if ch.isalnum()),"?").upper()
                sex=vieneu_voices.gender(name) if src=="VieNeu" else ""
                low=" "+edit_catalog.fold(name)+" "
                if not sex:sex="Nữ" if any(k in low for k in (" nu ","female"," girl"," co gai"," chi "," me ")) else ("Nam" if any(k in low for k in (" nam ","male"," boy"," anh "," ong "," chang ")) else "")
                palette=("#4f86e8","#d9648a","#9b6bff","#14a38b","#d8893a","#5c7cfa")
                color="#d9648a" if sex=="Nữ" else ("#4f86e8" if sex=="Nam" else palette[sum(map(ord,name))%len(palette)])
            cx=w/2.0
            cell.create_oval(cx-15,6,cx+15,36,fill=color,outline="")
            pv=self.__dict__.get("_pv")
            if pv and pv["v"]==v:                                              # dang tao / dang phat cau nghe thu
                cell.create_oval(cx-15,6,cx+15,36,fill="#15181f",outline=MINT,width=2)
                if pv["state"]=="play":
                    for k_,hh in enumerate((5,9,7)):cell.create_rectangle(cx-7+k_*5,21-hh,cx-4+k_*5,21+hh,fill=MINT,outline="")
                else:cell.create_text(cx,19,text="•••",fill=MINT,font=(UI,10,"bold"))
            else:cell.create_text(cx,21,text=letter,fill="#ffffff",font=(UI,11,"bold"))
            short=name if len(name)<=14 else name[:13]+"…"                   # mot dong: o gon nhu CapCut, ten day du hien o dong «Đang chọn»
            cell.create_text(cx,49,text=short,fill=WHITE,font=(UI,8,"bold" if on else "normal"),justify="center")
            cell.create_text(cx,h-10,text=tag[:16],fill=MUTED,font=(UI,7))
            if v in self.__dict__.get("_voice_favs",()):cell.create_text(11,12,text="★",fill="#ffd24a",font=(UI,9))
            if on:
                cell.create_oval(w-19,6,w-6,19,fill=MINT,outline="")
                cell.create_text(w-12.5,12.5,text="✓",fill="#0b0f14",font=(UI,8,"bold"))
            cell._on=on
        except tk.TclError:pass
    def _paint_voice_grid(self):
        cur=self.tts_voice.get()
        for v,cell in self.__dict__.get("voice_cells",{}).items():
            if getattr(cell,"_on",None)!=(v==cur):self._draw_voice_tile(v)
        pick=self.__dict__.get("voice_pick")
        if pick is not None:
            try:pick.configure(text="Đang chọn: "+("giọng ở tab Lồng tiếng" if cur==TTS_AUTO else self._voice_name(cur)))
            except tk.TclError:pass
    def _voice_click(self,v):
        """Bấm một giọng như CapCut: chọn luôn và nghe thử; bấm lại đúng giọng đang phát thì dừng."""
        pv=self.__dict__.get("_pv")
        self.tts_voice.set(v)
        if pv and pv["v"]==v:self.stop_preview();return
        self.preview_voice(v)
    def preview_voice(self,v):
        self.stop_preview()
        make=getattr(self.__dict__.get("app"),"voice_preview",None)
        if make is None:return
        pv=self._pv=dict(v=v,state="load",stop=None,proc=None,timer=None)
        self._redraw_tile(v)
        name="giọng ở tab Lồng tiếng" if v==TTS_AUTO else self._voice_name(v)
        self.message.set("Đang tạo câu nghe thử: "+name+"…")
        def done(path,why):
            if self.__dict__.get("_pv") is not pv:return
            if why:self.stop_preview();self.message.set("Chưa nghe thử được %s: %s"%(name,why));return
            try:self._play_preview(pv,path)
            except Exception as e:self.stop_preview();self.message.set("Chưa phát được câu nghe thử: %s"%e);return
            self.message.set("Đang nghe thử: "+name)
        done.note=lambda text:self.message.set(text) if self.__dict__.get("_pv") is pv else None
        try:pv["stop"]=make(v,done)
        except Exception as e:self.stop_preview();self.message.set("Chưa nghe thử được %s: %s"%(name,e))
    def _play_preview(self,pv,path):
        import shutil,subprocess,sys,wave
        try:
            with wave.open(str(path),"rb") as w:secs=w.getnframes()/float(w.getframerate() or 1)
        except (OSError,EOFError,wave.Error):secs=4.
        if sys.platform=="win32":
            import winsound
            winsound.PlaySound(str(path),winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
        elif sys.platform=="darwin":pv["proc"]=subprocess.Popen(["afplay",str(path)])
        else:
            player=shutil.which("ffplay")
            if not player:raise RuntimeError("chưa có trình phát ffplay")
            pv["proc"]=subprocess.Popen([player,"-nodisp","-autoexit","-loglevel","error",str(path)])
        pv["state"]="play";self._redraw_tile(pv["v"])
        def over():
            if self.__dict__.get("_pv") is pv:self.stop_preview();self.message.set("")
        pv["timer"]=self.after(int(secs*1000)+200,over)
    def stop_preview(self):
        pv=self.__dict__.get("_pv")
        if not pv:return
        self._pv=None
        if pv.get("stop") is not None:pv["stop"].set()
        if pv.get("timer"):
            try:self.after_cancel(pv["timer"])
            except (tk.TclError,ValueError):pass
        if pv["state"]=="play":
            import sys
            if sys.platform=="win32":
                try:
                    import winsound
                    winsound.PlaySound(None,0)
                except Exception:pass
            elif pv.get("proc") is not None and pv["proc"].poll() is None:pv["proc"].terminate()
        self._redraw_tile(pv["v"])
    def _redraw_tile(self,v):
        if v in self.__dict__.get("voice_cells",{}):self._draw_voice_tile(v)
    def _tts_voices(self):
        """Mo o «Giọng đọc»: nap lai danh sach (giong CapCut dang chon + cac giong ★ clone moi them)."""
        try:vals=tuple(getattr(self.app,"tts_voice_choices",lambda:[TTS_AUTO])())
        except Exception:vals=(TTS_AUTO,)
        self.tts_combo.configure(values=vals or (TTS_AUTO,))
        if self.tts_voice.get() not in vals:self.tts_voice.set(vals[0])
        self._voice_all=tuple(vals or (TTS_AUTO,))
        try:self.draw_voice_grid()
        except Exception:pass
    def _tile_samples(self):
        """Nap anh dai dien (mot khung) cho moi o hoat anh; o nao chua co mau thi tao ngam tung o mot (nhe cho may 4 GB)."""
        import edit_tilesamples as TS
        posters=self.__dict__.setdefault("_tile_posters",{})
        missing=[]
        for (field,name),cell in self.__dict__.get("anim_tile_cells",{}).items():
            if name=="Không" or (field,name) in posters:continue
            path=TS.find(field,name)
            if path is None:missing.append((field,name));continue
            self._tile_set_poster(field,name,path)
        if missing and not self.__dict__.get("_tile_busy"):
            self._tile_busy=True
            import threading
            def work(todo=list(missing)):
                try:
                    ff=self.ff()
                    for field,name in todo:
                        try:path=TS.make(ff,field,name)
                        except Exception:continue
                        self.q.put(("call",lambda f=field,n=name,p=path:self._tile_set_poster(f,n,p)))
                except Exception:pass
                finally:self._tile_busy=False
            threading.Thread(target=work,daemon=True).start()
    def _tile_set_poster(self,field,name,path,cell=None):
        import edit_tilesamples as TS
        cell=cell or self.__dict__.get("anim_tile_cells",{}).get((field,name))
        if cell is None:return
        try:
            frs=TS.frames(path)
            pic=frs[-1][0] if field=="anim_in" else frs[0][0]
            ph=ImageTk.PhotoImage(TS.rounded(pic) if field in ("vfx","tr") else pic)
            self.__dict__.setdefault("_tile_posters",{})[(field,name)]=(ph,path)
            self.__dict__.setdefault("_tile_cell_of",{})[(field,name)]=cell
            cell._photo=ph                                  # moi o giu anh cua no: luoi ben trai va ben phai cung hien mot muc
            cell.configure(image=ph,compound="top",width=74,height=96 if field in ("vfx","tr") else 68)
        except (OSError,ValueError,tk.TclError,IndexError):pass
    def _tile_play(self,field,name,cells=None):
        import edit_tilesamples as TS
        self._tile_stop()
        got=self.__dict__.get("_tile_posters",{}).get((field,name))
        cell=self.__dict__.get("_tile_cell_of",{}).get((field,name)) or self.__dict__.get("anim_tile_cells",{}).get((field,name))
        if not got or cell is None:return
        try:seq=[(ImageTk.PhotoImage(TS.rounded(im) if field in ("vfx","tr") else im),ms) for im,ms in TS.frames(got[1])]
        except (OSError,ValueError):return
        state={"i":0,"seq":seq,"key":(field,name),"job":None}
        self._tile_anim=state
        def step():
            if self.__dict__.get("_tile_anim") is not state:return
            ph,ms=seq[state["i"]%len(seq)];state["i"]+=1
            try:cell.configure(image=ph)
            except tk.TclError:return
            state["job"]=self.after(max(40,int(ms or 100)),step)
        step()
    def _tile_stop(self,field=None,name=None):
        st=self.__dict__.get("_tile_anim")
        if not st:return
        self._tile_anim=None
        if st.get("job"):
            try:self.after_cancel(st["job"])
            except Exception:pass
        got=self.__dict__.get("_tile_posters",{}).get(st["key"]);cell=self.__dict__.get("_tile_cell_of",{}).get(st["key"]) or self.__dict__.get("anim_tile_cells",{}).get(st["key"])
        if got and cell is not None:
            try:cell.configure(image=got[0])
            except tk.TclError:pass
    def _paint_anim_tiles(self,o):
        for (field,name),cell in self.__dict__.get("anim_tile_cells",{}).items():
            on=(o.get(field) or "Không")==name if o else name=="Không"
            try:cell.configure(bg=MINT if on else PANEL2,fg="#0b0f14" if on else WHITE)
            except tk.TclError:pass
    def pick_anim(self,field,name):
        """Bam o hoat anh: ap cho lop chu dang chon (hoac ca cum quet chon) roi chay thu ngay tren khung xem."""
        if self._export_lock():return
        targets=[l for l in self._picked_texts()] or ([self.current()] if self.current() is not None and self.current().get("kind")=="text" else [])
        if not targets:return
        if any((l.get(field) or "Không")!=name for l in targets):
            self.checkpoint()
            for l in targets:
                if name=="Không":l.pop(field,None)
                else:l[field]=name
            self.dirty=True
        if field in self.fields:self.fields[field].set(name)
        self._paint_anim_tiles(targets[0]);self.draw_timeline()
        soon=getattr(self,"_autosave_soon",None)
        if callable(soon):
            try:soon()
            except Exception:pass
        self.preview_anim(targets[0])
    def preview_anim(self,layer):
        """Chay thu hoat anh chu tren khung xem (tu dau lop chu, toi da 3 giay) roi tra vach phat ve cho cu."""
        job=self.__dict__.get("_anim_job")
        if job:
            try:self.after_cancel(job)
            except Exception:pass
        if self.__dict__.get("play_start") is not None:return
        if self.__dict__.get("_anim_back") is None:self._anim_back=self.t
        st=float(layer.get("start",0));en=min(float(layer.get("end",st+1)),st+3.)
        t0=time.monotonic()
        def step():
            now=st+(time.monotonic()-t0)
            if now>=en or self.__dict__.get("play_start") is not None:
                self.t=self.__dict__.pop("_anim_back",None) or self.t
                self._anim_job=None
                try:self.draw()
                except Exception:pass
                return
            self.t=now
            try:self.draw(request=False)
            except Exception:pass
            self._anim_job=self.after(40,step)
        step()
    ADJ_PRESETS=(("⊘ Bỏ",{}),("Sáng hơn",dict(br=25)),("Tối hơn",dict(br=-25)),("Tương phản",dict(ct=30)),("Mềm",dict(ct=-25,sa=-10)),("Rực màu",dict(sa=35)),
                 ("Nhạt màu",dict(sa=-40)),("Ấm",dict(wm=30)),("Lạnh",dict(wm=-30)),("Hoàng hôn",dict(wm=35,sa=15,br=-5)),("Điện ảnh",dict(ct=20,sa=-15,wm=-8)),("Đen trắng",dict(sa=-100)))
    def apply_adj_preset(self,name,vals):
        """Dieu chinh nhanh (kieu CapCut tab «Điều chỉnh»): dat do sang / tuong phan / bao hoa / do am cho clip dang chon (⊘ = ve 0)."""
        if self._export_lock():return
        i=self._look_target()
        if i is None:self.say("Chọn một clip video trước.");return
        o=copy.copy(self.p["clips"][i])
        for k in ("br","ct","sa","wm","hu"):
            if k in vals:o[k]=float(vals[k])
            else:o.pop(k,None)
        if o!=self.p["clips"][i]:
            self.checkpoint();self.p["clips"][i]=o;self.sel=("clips",i);self.refresh();self._autosave_soon();self.message.set("Đã áp điều chỉnh «%s»."%name.replace("⊘ ",""))
        self._multi_force(("br","ct","sa","wm","hu"))
    CLIP_TABS=(("basic","Video"),("audio","Âm thanh"),("speed","Tốc độ"),("fx","Hoạt ảnh"),("adjust","Điều chỉnh"))
    CLIP_TAB_KEYS={"bg":set(),"smooth":set(),"basic":{"start","end","zoom","ox","oy","adj_turn","adj_fi","adj_fo","opacity","anim_in","anim_loop","anim_out","anim_di","anim_do"},"mask":set(),
                   "audio":{"gain","start","end"},"speed":{"speed"},
                   "adjust":{"sec_adj","adj_flt","adj_flta","adj_br","adj_ct","adj_sa","adj_wm","adj_hu"}|{"adj_"+k for k in edit_fx.KEYS}}
    def show_clip_tab(self,key):
        if key==self.__dict__.get("_clip_tab"):return
        self._clip_tab=key;self.inspect()
    def _clip_tab_allowed(self,allowed,o):
        """Loc cac hang thuoc tinh theo tab dang mo (kieu CapCut). «Hiệu ứng» = moi o con lai cua nhom hieu ung / chuyen canh."""
        tab=self.__dict__.get("_clip_tab","basic")
        if tab=="fx":                                      # «Hiệu ứng động»: luoi o + thanh thoi luong / cuong do cua muc dang mo
            sub=self.__dict__.get("_canim","in")
            return set(allowed)&({"adj_trd"} if sub=="in" and o.get("tr") else {"adj_vfxa","adj_vfxs"} if sub=="combo" and o.get("vfx") else set())     # chua chon muc nao thi chua hien thanh
        keys=self.CLIP_TAB_KEYS.get(tab,set())
        if not o.get("flt"):keys=keys-{"adj_flta"}          # thanh cuong do chi hien khi da chon bo loc (kieu CapCut)
        if tab=="basic" and self.sel and self.sel[0]=="layers":keys=keys|{"gain","rot"}    # video chong: am luong ngay o tab Video; anh / video chong: xoay
        return set(allowed)&keys
    CANIM=(("in","Vào"),("out","Ra"),("combo","Kết hợp"))
    def _make_clip_anim(self,pane):
        """Tab «Hiệu ứng động» cua clip kieu CapCut: Vào | Ra | Kết hợp, o tim, chip nhom (★, Thinh hanh...), luoi o co hinh mau, ⊘ bo, thanh thoi luong / toc do."""
        import edit_catalog
        box=self.canim_box=tk.Frame(pane,bg=PANEL);self._canim="in";self.canim_group={"in":edit_catalog.ALL,"out":edit_catalog.ALL,"combo":edit_catalog.ALL}
        st=self.canim_head=tk.Frame(pane,bg=PANEL2);self.canim_tabs={}                       # Vào | Ra | Kết hợp; thanh chinh nam giua hang nay va luoi o
        for k,lab in self.CANIM:
            lb=tk.Label(st,text=lab,bg=PANEL2,fg=MUTED,font=FONTS,pady=4,cursor="hand2");lb.pack(side="left",fill="x",expand=True)
            lb.bind("<Button-1>",lambda e,k=k:self._canim_set(k));self.canim_tabs[k]=lb
        sr=tk.Frame(box,bg=PANEL2,highlightthickness=1,highlightbackground=FRAME);sr.pack(fill="x",pady=(0,4))
        tk.Label(sr,text="⌕",bg=PANEL2,fg=MUTED,font=(UI,10)).pack(side="left",padx=(6,2))
        self.canim_q=tk.StringVar(self,value="")
        tk.Entry(sr,textvariable=self.canim_q,bg=PANEL2,fg=WHITE,insertbackground=WHITE,relief="flat",bd=0,font=FONTS).pack(side="left",fill="x",expand=True,ipady=3)
        self.canim_q.trace_add("write",lambda *a:self.after_idle(self.draw_clip_anim))
        self.canim_chips=tk.Frame(box,bg=PANEL);self.canim_chips.pack(fill="x")
        self.canim_grid=tk.Frame(box,bg=PANEL);self.canim_grid.pack(fill="x",pady=(4,0))
        self.canim_dur=tk.Frame(box,bg=PANEL)
        tk.Label(self.canim_dur,text="Thời lượng",bg=PANEL,fg=MUTED,anchor="w",font=FONTS).pack(fill="x")
        self.canim_dvar=tk.StringVar(self,value="0.5")
        edit_slider.GlossSlider(self.canim_dur,self.canim_dvar,edit_vfx.TRD_MIN,edit_vfx.TRD_MAX,step=.05,fmt="%.2fs",default=.5,live=None,
                                done=self._canim_dur_done,width=100).pack(fill="x")
        self.canim_cells={}
    def _canim_set(self,k):
        self._canim=k;self.inspect()
    def _canim_kind(self):
        return "vfx" if self._canim=="combo" else "tr"
    def draw_clip_anim(self):
        import edit_catalog
        c=self.current() if self.sel and self.sel[0]=="clips" else None
        if c is None:return
        sub=self._canim;kind=self._canim_kind()
        for k,lb in self.canim_tabs.items():
            try:lb.configure(fg=WHITE if k==sub else MUTED,bg=FRAME if k==sub else PANEL2)
            except tk.TclError:pass
        favs=edit_catalog.load_favs().get(kind,[])
        for w_ in self.canim_chips.winfo_children():w_.destroy()
        for n_,g in enumerate(edit_catalog.categories(kind)):
            on=g==self.canim_group[sub]
            lb=tk.Label(self.canim_chips,text="★" if g==edit_catalog.FAV else g,bg=MINT if on else PANEL2,fg="#0b0f14" if on else MUTED,font=(UI,8),padx=6,pady=2,cursor="hand2")
            lb.grid(row=n_//4,column=n_%4,padx=1,pady=1,sticky="ew");lb.bind("<Button-1>",lambda e,g=g:(self.canim_group.__setitem__(sub,g),self.draw_clip_anim()))
        for c_ in range(4):self.canim_chips.columnconfigure(c_,weight=1)
        self._tile_stop()
        for w_ in self.canim_grid.winfo_children():w_.destroy()
        names=edit_catalog.names(kind,self._look_names(kind),self.canim_group[sub],self.canim_q.get(),favs)
        cur={"in":edit_vfx.TRANS_NAME.get(c.get("tr"),"Không"),"out":edit_vfx.TRANS_NAME.get(c.get("tro"),"Không"),"combo":edit_vfx.NAME_OF.get(c.get("vfx"),"Không")}[sub]
        self.canim_cells={}
        import edit_tilesamples as TS
        for i,n in enumerate(names[:60]):
            lab="⊘ Không có" if n=="Không" else (("★ " if n in favs else "")+n)
            on=n==cur
            cell=tk.Label(self.canim_grid,text=lab,bg=MINT if on else PANEL2,fg="#0b0f14" if on else WHITE,font=(UI,8),wraplength=74,width=11,height=2,cursor="hand2",highlightthickness=1,highlightbackground=FRAME)
            cell.grid(row=i//3,column=i%3,padx=2,pady=2,sticky="nsew")
            cell.bind("<Button-1>",lambda e,n=n:self.pick_clip_anim(n))
            if n!="Không":
                cell.bind("<Button-3>",lambda e,n=n:(edit_catalog.toggle_fav(kind,n),self.draw_clip_anim()))
                k=edit_vfx.ID_OF.get(n) if kind=="vfx" else edit_vfx.TRANS_ID.get(n)
                path=TS.find(kind,k)
                if path is not None:
                    self._tile_set_poster(kind,k,path,cell=cell)
                    cell.bind("<Enter>",lambda e,k=k:self._tile_play(kind,k),add="+");cell.bind("<Leave>",lambda e:self._tile_stop(),add="+")
            self.canim_cells[n]=cell
        for c_ in range(3):self.canim_grid.columnconfigure(c_,weight=1)
        if sub=="out" and c.get("tro"):
            self.canim_dvar.set("%g"%round(float(c.get("trod") or edit_vfx.trans_len(edit_vfx.out_clip(c))),2));self.canim_dur.pack(fill="x",pady=(6,0))
        else:self.canim_dur.pack_forget()
    def pick_clip_anim(self,name):
        if self._export_lock():return
        sub=self._canim
        if sub=="out":
            i=self._look_target()
            if i is None:self.say("Chọn một clip video trước.");return
            o=copy.copy(self.p["clips"][i]);k=edit_vfx.TRANS_ID.get(name)
            if k:o["tro"]=k
            else:o.pop("tro",None);o.pop("trod",None)
            if o!=self.p["clips"][i]:
                self.checkpoint();self.p["clips"][i]=o;self.sel=("clips",i);self.refresh();self._autosave_soon()
            self._multi_force(("tro","trod"))
        else:self.pick_look(name,kind=self._canim_kind())
        self.inspect()
    def _canim_dur_done(self):
        i=self._look_target()
        if i is None or self._export_lock():return
        try:v=core.clamp(float(str(self.canim_dvar.get()).replace(",",".").rstrip("s")),edit_vfx.TRD_MIN,edit_vfx.TRD_MAX)
        except ValueError:return
        o=copy.copy(self.p["clips"][i]);o["trod"]=round(v,2)
        if o!=self.p["clips"][i]:
            self.checkpoint();self.p["clips"][i]=o;self.refresh();self._autosave_soon()
        self._multi_force(("trod",))
    def align_to(self,k):
        """Can le kieu CapCut: clip hang Video doi lech (ox / oy) theo thu phong; lop anh / video / chu doi x / y theo kich thuoc."""
        o=self.current()
        if o is None or self._export_lock():return
        self.checkpoint()
        if self.sel[0]=="clips":
            z=core.clip_zoom(o);ox,oy=core.clip_shift(o);e=(z-1)/2
            if k=="l":ox=e
            elif k=="r":ox=-e
            elif k=="cx":ox=0.
            elif k=="t":oy=e
            elif k=="b":oy=-e
            elif k=="cy":oy=0.
            self._set_xform(o,z,max(-1,min(1,ox)),max(-1,min(1,oy)))
        else:
            hw=float(o.get("w",.3))/2 if o.get("kind")!="text" else (self._view_ext[0]/2 if self.__dict__.get("_view_ext") else .2)
            hh=float(o.get("h",.3))/2 if o.get("kind")!="text" else (self._view_ext[1]/2 if self.__dict__.get("_view_ext") else .05)
            if k=="l":o["x"]=hw
            elif k=="r":o["x"]=1-hw
            elif k=="cx":o["x"]=.5
            elif k=="t":o["y"]=hh
            elif k=="b":o["y"]=1-hh
            elif k=="cy":o["y"]=.5
        self.refresh();self._autosave_soon()
    def set_clip_num(self,key,value,final=False):
        if self.__dict__.get("_filling") or not self.sel or self.sel[0]!="clips":return
        o=self.current()
        if o is None or o.get("gap"):return
        if self._export_lock():return
        try:v=float(str(getattr(self,key+"_var").get() if value is None else value).replace(",","."))
        except ValueError:return
        if not self.__dict__.get("_sm_undo"):self.checkpoint();self._sm_undo=True
        if v<.5:o.pop(key,None)
        else:o[key]=round(v)
        self._multi_sync();self.draw()
        if final:self._sm_undo=False;self._autosave_soon()
    BEAUTY=(("Tự nhiên",(30,20,15)),("Trắng sáng",(45,60,10)),("Hồng hào",(35,25,60)),("Tắt",(0,0,0)))      # (mịn, trắng, hồng)
    def _beauty_show(self,o):
        self._filling=True
        try:
            for k,var in (("sm",self.sm_var),("skw",self.skw_var),("skr",self.skr_var)):var.set("%g"%float(o.get(k,0) or 0))
        finally:self._filling=False
    def set_beauty(self,vals):
        if not self.sel or self.sel[0]!="clips" or self._export_lock():return
        o=self.current()
        if o is None or o.get("gap"):return
        self.checkpoint()
        for k,v in zip(("sm","skw","skr"),vals):
            if v:o[k]=v
            else:o.pop(k,None)
        self._beauty_show(o);self.draw();self._autosave_soon();self._multi_force(("sm","skw","skr"))
    def beauty_all(self):
        """Chep muc lam dep cua clip dang chon sang moi clip video (video da cat thanh nhieu doan)."""
        if not self.sel or self.sel[0]!="clips" or self._export_lock():return
        o=self.current()
        if o is None or o.get("gap"):return
        self.checkpoint();n=0
        for c in self.p["clips"]:
            if c.get("gap"):continue
            for k in ("sm","skw","skr"):
                if o.get(k):c[k]=o[k]
                else:c.pop(k,None)
            n+=1
        self.draw();self._autosave_soon();self.message.set("Đã áp mức làm đẹp cho %d clip. Ctrl+Z để hoàn tác."%n)
    def set_clip_opt(self,key,on):
        if self.__dict__.get("_filling") or not self.sel or self.sel[0]!="clips":return
        o=self.current()
        if o is None or self._export_lock():return
        if bool(o.get(key))!=bool(on):
            self.checkpoint()
            if on:o[key]=True
            else:o.pop(key,None)
            self.clip_stab.set(bool(o.get("stab")));self.draw();self._autosave_soon()
        self._multi_force((key,))
    def _make_mask_box(self,pane):
        """Tab «Mặt nạ» kieu CapCut: bat / tat, 6 hinh, vi tri X Y, xoay, rong cao, lam mo vien, bo goc, dao nguoc. Keo la thay ngay tren khung xem."""
        import edit_mask
        box=self.mask_box=tk.Frame(pane,bg=PANEL)
        head=tk.Frame(box,bg=PANEL);head.pack(fill="x",pady=(4,4))
        self.mask_on=tk.BooleanVar(value=False);self.mask_inv=tk.BooleanVar(value=False)
        sw=Switch(head,"Mặt nạ",self.mask_on,font=FONTB);sw.pack(side="left")
        for w_ in (sw.cv,sw.lb):w_.bind("<ButtonRelease-1>",lambda e:self.after(30,lambda:self.mask_toggle(self.mask_on.get())),add="+")
        T.Btn(head,"↺",self.mask_reset,kind="soft",padx=8,pady=2,font=FONTS).pack(side="right")
        sw2=Switch(head,"Đảo ngược",self.mask_inv,font=FONTS);sw2.pack(side="right",padx=(0,10))
        for w_ in (sw2.cv,sw2.lb):w_.bind("<ButtonRelease-1>",lambda e:self.after(30,lambda:self.mask_set("inv",self.mask_inv.get(),final=True)),add="+")
        grid=tk.Frame(box,bg=PANEL);grid.pack(fill="x");self.mask_cells={}
        for k,(t,name) in enumerate(edit_mask.SHAPES):
            cell=tk.Label(grid,text=edit_mask.ICON[t]+"\n"+name,bg=PANEL2,fg=WHITE,font=(UI,8),width=10,height=3,cursor="hand2",highlightthickness=1,highlightbackground=FRAME)
            cell.grid(row=k//3,column=k%3,padx=2,pady=2,sticky="nsew");cell.bind("<Button-1>",lambda e,t=t:self.mask_pick(t))
            self.mask_cells[t]=cell
        for c_ in range(3):grid.columnconfigure(c_,weight=1)
        tk.Label(box,text="CÀI ĐẶT MẶT NẠ",bg=PANEL,fg=MINT,anchor="w",font=(UI,8,"bold")).pack(fill="x",pady=(8,2))
        self.mask_vars={};self.mask_rows={}
        for key,cap,lo,hi,step,fmt,dflt in (("x","Vị trí X",-50,50,.5,"%g%%",0),("y","Vị trí Y",-50,50,.5,"%g%%",0),("rot","Xoay",-180,180,1,"%g°",0),
                                            ("w","Rộng",1,200,1,"%g%%",50),("h","Cao",1,200,1,"%g%%",50),("fe","Làm mờ viền",0,100,1,"%g",0),("rd","Bo góc",0,100,1,"%g",0)):
            r=tk.Frame(box,bg=PANEL);r.pack(fill="x",pady=1);self.mask_rows[key]=r
            tk.Label(r,text=cap,bg=PANEL,fg=MUTED,anchor="w",font=FONTS).pack(fill="x")
            var=self.mask_vars[key]=tk.StringVar(self,value=str(dflt))
            bar=edit_slider.GlossSlider(r,var,lo,hi,step=step,fmt=fmt,default=dflt,live=lambda v,k=key:self.mask_set(k,v),done=lambda k=key:self.mask_set(k,None,final=True),width=100)
            bar.pack(fill="x")
        self.mask_hint=tk.Label(box,text="",bg=PANEL,fg=MUTED,font=(UI,8),anchor="w",justify="left",wraplength=240);self.mask_hint.pack(fill="x",pady=(4,0))
    MASK_SCALE={"x":100.,"y":100.,"w":100.,"h":100.,"rot":1.,"fe":1.,"rd":1.}
    def _mask_target(self):
        o=self.current()
        if o is None or not self.sel:return None
        if self.sel[0]=="clips" and not o.get("gap"):return o
        if self.sel[0]=="layers" and o.get("kind") in ("image","video") and not o.get("shape"):return o
        return None
    def _paint_mask(self):
        import edit_mask
        o=self._mask_target();m=edit_mask.get(o) if o is not None else None
        self.mask_on.set(bool(m));self.mask_inv.set(bool(m and m.get("inv")))
        for t,cell in self.mask_cells.items():
            on=bool(m) and m.get("t")==t
            try:cell.configure(bg=MINT if on else PANEL2,fg="#0b0f14" if on else WHITE)
            except tk.TclError:pass
        self._filling=True
        try:
            for k,var in self.mask_vars.items():
                v=(m or {}).get(k,{"w":.5,"h":.5}.get(k,0.))
                var.set("%g"%round(float(v)*self.MASK_SCALE[k],2))
        finally:self._filling=False
        for k in ("w","h","rd"):
            r=self.mask_rows[k];show=bool(m) and not (k=="rd" and m.get("t")!="rect") and not (k=="w" and m.get("t") in ("split","film")) and not (k=="h" and m.get("t")=="split")
            if show:r.pack(fill="x",pady=1,before=self.mask_hint)
            else:r.pack_forget()
        self.mask_hint.configure(text="" if m else "Chọn một hình để đặt mặt nạ cho "+("clip." if self.sel and self.sel[0]=="clips" else "lớp này."))
    def mask_pick(self,t):
        import edit_mask
        o=self._mask_target()
        if o is None or self._export_lock():return
        old=edit_mask.get(o)
        self.checkpoint()
        m=edit_mask.new(t)
        if old:m.update({k:old[k] for k in ("x","y","rot","fe","inv") if k in old})
        o["mask"]=m;self._paint_mask();self.draw();self._autosave_soon();self._multi_force(("mask",))
    def mask_toggle(self,on):
        import edit_mask
        o=self._mask_target()
        if o is None or self._export_lock():return
        if on and not edit_mask.get(o):self.mask_pick("rect");return
        if not on and edit_mask.get(o):
            self.checkpoint();o.pop("mask",None);self._paint_mask();self.draw();self._autosave_soon()
        if not on:self._multi_force(("mask",))
    def mask_reset(self):
        import edit_mask
        o=self._mask_target();m=edit_mask.get(o) if o is not None else None
        if m is None or self._export_lock():return
        self.checkpoint();o["mask"]=edit_mask.new(m["t"]);self._paint_mask();self.draw();self._autosave_soon()
    def mask_set(self,key,value,final=False):
        import edit_mask
        if self.__dict__.get("_filling"):return
        o=self._mask_target();m=edit_mask.get(o) if o is not None else None
        if m is None:return
        if self._export_lock():self._paint_mask();return
        if not self.__dict__.get("_mask_undo"):self.checkpoint();self._mask_undo=True
        if key=="inv":m["inv"]=bool(value)
        else:
            try:v=float(str(self.mask_vars[key].get() if value is None else value).replace(",",".").rstrip("%°"))
            except ValueError:return
            m[key]=v/self.MASK_SCALE[key]
        self.draw()
        if final:self._mask_undo=False;self._autosave_soon()
    def show_text_sub(self,key):
        """Lop chu, tab «Văn bản»: «Cơ bản» (chu, phong, co, B I U...) | «Bong bóng» | «Hiệu ứng» (kieu dung san, vien, nen, bong)."""
        if key==self.__dict__.get("_text_sub"):return
        try:self.live_text()
        except Exception:pass
        self._text_sub=key;self.inspect()
    def show_text_tab(self,key):
        """Doi tab cua lop chu: «Văn bản» / «Đọc văn bản». Dang go chu thi ap chu truoc khi doi."""
        if key==self.__dict__.get("_text_tab"):return
        try:self.live_text()
        except Exception:pass
        self._text_tab=key;self.inspect()
    def _picked_texts(self):
        """Cac lop chu dang chon: quet chon nhieu dong (khung keo / Ctrl+bam) thi lay het, khong thi lop dang chon (neu la chu)."""
        keys=self.__dict__.get("_group_selection") or ()
        out=[]
        for key in sorted(keys,key=lambda k:(k[0],k[1])):
            if key[0]=="layers" and 0<=key[1]<len(self.p["layers"]) and self.p["layers"][key[1]].get("kind")=="text":out.append(self.p["layers"][key[1]])
        if not out and self.sel and self.sel[0]=="layers" and 0<=self.sel[1]<len(self.p["layers"]) and self.p["layers"][self.sel[1]].get("kind")=="text":
            out=[self.p["layers"][self.sel[1]]]
        return sorted(out,key=lambda l:float(l["start"]))
    def read_text_layers(self,scope):
        """«Đọc chữ này» / «Đọc tất cả phụ đề»: đọc chữ bằng giọng CapCut (giọng + tốc độ đang chọn ở tab Lồng tiếng) và thêm clip giọng MỚI ngay vị trí chữ.
        Không xóa giọng cũ (khác nút gửi giọng từ tab khác). Đọc dài hơn thời gian chữ hiện thì tự tăng tốc (tối đa 2×) cho khỏi đè câu sau."""
        if self._export_lock():return
        o=self.current()
        if scope=="sel":
            layers=self._picked_texts()
        elif scope=="one":
            layers=[o] if o is not None and self.sel and self.sel[0]=="layers" and o.get("kind")=="text" else []
        else:
            texts=[l for l in self.p["layers"] if l.get("kind")=="text"]
            layers=sorted([l for l in texts if core.is_sub_line(l)] or texts,key=lambda l:l["start"])
            if core.has_translations(layers):                      # song ngu: doc MOT hang, doc ca hai thi giong de len nhau
                layers=[l for l in layers if bool(l.get("tl"))==(scope!="orig")]
        items=[(str(l.get("text","")).strip(),float(l["start"]),float(l["end"])-float(l["start"])) for l in layers if str(l.get("text","")).strip()]
        if not items:
            self.message.set("Chưa có chữ để đọc: chọn một lớp chữ có nội dung.");return
        run=getattr(self.app,"tts_for_edit",None)
        if run is None:
            self.err(ValueError("Chưa có bộ đọc TTS trong ứng dụng."));return
        voice=self.tts_voice.get()
        picked=bool(voice) and voice!=TTS_AUTO                        # moi giong bam trong luoi (★ / VieNeu / CapCut / Microsoft) deu phai duoc dung
        try:self._tts_said=self._voice_name(voice) if picked else ""  # ten giong ghi len thanh tieng (nhu CapCut)
        except Exception:self._tts_said=""
        self.message.set("Đang đọc %d dòng chữ bằng %s…"%(len(items),"giọng "+self._voice_name(voice) if picked else "giọng đang chọn ở tab Lồng tiếng"))
        run(items,self.add_tts_clips,voice=voice) if picked else run(items,self.add_tts_clips)
    def _tts_style(self):
        """Kieu giong cho clip TTS moi (o «Bộ lọc giọng / Cao độ / Âm lượng / Tốc độ» ngay duoi nut doc); gia tri loi thi dung mac dinh."""
        def num(var,lo,hi,default):
            try:return core.clamp(float(str(var.get()).replace(",",".")),lo,hi)
            except (ValueError,tk.TclError):return default
        eff=self.__dict__.get("tts_eff")
        pon=self.__dict__.get("tts_pitch_on")
        try:pon=bool(pon.get()) if pon is not None else False
        except (tk.TclError,AttributeError):pon=False
        return dict(fx=self.tts_fx.get(),eff=eff.get() if eff is not None else "Không",pitch=pon,semitones=num(self.tts_pitch,-12,12,0.),gain=num(self.tts_gain,0,core.VOICE_GAIN_MAX,1.),speed=num(self.tts_speed,.5,2.,1.))
    def add_tts_clips(self,results):
        """Them cac clip giong da doc (moi dong 1 clip, dung `start` cua chu). Dai hon cho chu (slot) thi tang toc toi da 2× cho vua."""
        if not results or self._export_lock():return
        self.checkpoint();first=len(self.p["audio"]);fast=0;style=self._tts_style()
        for r in results:
            dur=float(r["dur"]);st=float(r["start"]);slot=float(r.get("slot") or 0);sp=1.
            if slot>.2 and dur>slot*1.02:sp=core.clamp(dur/slot,1.,2.);fast+=1
            sp=core.clamp(sp*style["speed"],.5,2.)
            item=dict(kind="audio",path=r["path"],start=st,end=st+dur/sp,raw=dur,gain=style["gain"],speed=round(sp,3),pitch=bool(style.get("pitch")),role="voice",label="Đọc: "+str(r.get("text",""))[:24])
            if self.__dict__.get("_tts_said"):item["voice"]=str(self._tts_said)[:60]
            if style["fx"] in core.VOICE_CHOICES[1:]:item["voice_fx"]=style["fx"]
            if style.get("eff") in core.VOICE_EFFECT_CHOICES[1:]:item["voice_eff"]=style["eff"]
            if abs(style["semitones"])>=.01:item["semitones"]=round(style["semitones"],2)
            self.p["audio"].append(item)
        self.sel=("audio",first);self.refresh()
        self.message.set("Đã thêm %d clip giọng đọc đúng vị trí chữ%s. Chỉnh tốc độ / âm lượng / cao độ ở bảng bên phải; Ctrl+Z để bỏ."%(len(results),f" ({fast} dòng được tăng tốc cho vừa chữ)" if fast else ""))
    def import_srt_voice(self, pieces, cues, source, source_gain, gain, style=None, voice_name=None, voice_rate=None, video_rate=1.):
        """Transfer processed voice; keep video clips and manually edited layers in place."""
        if self.rendering or self.aligning or self.scan_token:
            raise ValueError("Đợi việc trong Edit xong rồi thêm giọng.")
        import local_align, workdir
        patch = local_align.handoff_voice(self.p, pieces, cues, source_gain, gain, style, voice_name, voice_rate)
        if core.lane_flag(self.p,0,"lock"):
            clips,status=None,"protected"
        else:
            clips,status=local_align.handoff_video(self.p["clips"],source,video_rate)
        workdir.mark(Path(pieces[0]["file"]).parent.parent)
        self.checkpoint()
        self.p.update(patch)
        if clips is not None:self.p["clips"]=clips
        self.sel=("audio",len(self.p["audio"])-len(pieces))
        self.refresh()
        note=""
        if status in ("added","applied","already") and abs(video_rate-1.)>=.0005:
            note=f" Video: {video_rate:.2f}×."
        elif status in ("protected","absent") and abs(video_rate-1.)>=.0005:
            note=f" Chưa áp {video_rate:.2f}×: cần một clip gốc chưa cắt, chưa khóa."
        self.message.set("Đã thêm giọng theo mốc SRT. Không tự căn hay cắt nối video."+note)

    def cue_layers(self,cues,y=None):
        new=[dict(kind="text",text=c["text"],start=c["start"],end=c["end"],x=core.SUB_X,y=core.SUB_Y if y is None else y,font="Be Vietnam Pro",font_file="@Be Vietnam Pro",look=core.LOOKS[0],size=.048,sub=True) for c in cues]
        self.p["layers"].extend(new)
        return core.place_on_blur(self.p["layers"],new)       # da co vung che mo thi phu de moi hien tren do
    def subs_on_blur(self):
        """＋ Lớp → «Đặt chữ phụ đề lên vùng che mờ»: SRT hiện đúng chỗ đã che sub cứng của video."""
        if self._export_lock():return
        if not any(l["kind"]=="blur" for l in self.p["layers"]):
            return self.message.set("Chưa có vùng che mờ: bấm «Dò sub» hoặc ＋ Lớp → Thêm vùng che mờ, rồi đặt chữ lên đó.")
        if not any(l["kind"]=="text" for l in self.p["layers"]):
            return self.message.set("Chưa có chữ phụ đề: thêm SRT hoặc dùng phụ đề tự động trước.")
        self.checkpoint();n=core.place_on_blur(self.p["layers"]);self.refresh()
        self.message.set(f"Đã đặt {n} dòng chữ lên vùng che mờ. Chữ luôn nằm trên vùng mờ khi xem và xuất.")
    def add_srt(self):
        if self._export_lock():return
        p=self.ask_paths("Chọn phụ đề (SRT hoặc TXT)",{".srt",".txt"})
        if p:
            try:
                import jobs
                cs=self.txt_cues(p) if str(p).lower().endswith(".txt") else jobs.load_cues(p)
                if not cs:raise ValueError("Không có dòng phụ đề hợp lệ.")
                self.checkpoint();self.cue_layers(cs);self.sel=("layers",len(self.p["layers"])-len(cs));self.refresh()
            except Exception as e:self.err(e)
    def txt_cues(self,path):
        """Tep TXT: moi dong khong rong thanh mot dong phu de, noi tiep nhau tu vach phat (do dai theo so chu, 1,2 - 6 giay)."""
        raw=Path(path).read_bytes()
        for enc in ("utf-8-sig","utf-16","cp1258","latin-1"):
            try:text=raw.decode(enc);break
            except UnicodeDecodeError:continue
        t=float(self.t);out=[]
        for line in text.splitlines():
            line=re.sub(r"\s+"," ",line).strip()
            if not line:continue
            d=core.clamp(.45+len(line)*.065,1.2,6.)
            out.append(dict(text=line,start=round(t,3),end=round(t+d,3)));t+=d
        return out
    def find_replace(self):
        """Tim va thay trong moi lop chu (kieu CapCut): tim tiep tung cho, thay cho dang chon hoac thay het (mot buoc Hoan tac)."""
        if self._export_lock():return
        w=self.__dict__.get("_fr_win")
        try:
            if w is not None and w.winfo_exists():w.deiconify();w.lift();return
        except Exception:pass
        w=self._fr_win=tk.Toplevel(self);w.title("Tìm và thay");w.configure(bg=BG);w.transient(self.winfo_toplevel());w.resizable(False,False)
        find=tk.StringVar(w);repl=tk.StringVar(w);case=tk.BooleanVar(w,value=False);info=tk.StringVar(w,value="")
        for label,var in (("Tìm",find),("Thay bằng",repl)):
            r=tk.Frame(w,bg=BG);r.pack(fill="x",padx=14,pady=(10,0))
            tk.Label(r,text=label,width=10,anchor="w",bg=BG,fg=WHITE,font=FONT).pack(side="left")
            e=T.entry(r,var,width=30,font=FONT);e.pack(side="left",fill="x",expand=True)
            if var is find:e.focus_set();e.bind("<Return>",lambda ev:nxt())
        Switch(w,"Phân biệt chữ hoa / thường",case,font=FONTS).pack(anchor="w",padx=14,pady=(8,0))
        tk.Label(w,textvariable=info,bg=BG,fg=MUTED,font=FONTS,anchor="w").pack(fill="x",padx=14,pady=(6,0))
        state={"i":-1}
        def rx():
            q=find.get()
            return re.compile(re.escape(q),0 if case.get() else re.I) if q else None
        def texts():
            return sorted([j for j,l in enumerate(self.p["layers"]) if l.get("kind")=="text"],key=lambda j:float(self.p["layers"][j].get("start",0)))
        def hits():
            r=rx()
            return [j for j in texts() if r and r.search(str(self.p["layers"][j].get("text","")))] if r else []
        def show(j):
            self.sel=("layers",j);self._group_selection=frozenset();self.t=float(self.p["layers"][j].get("start",0))+.01;self.refresh()
        def nxt():
            hs=hits()
            if not hs:info.set("Không tìm thấy." if find.get() else "Nhập chữ cần tìm.");return
            cur=self.sel[1] if self.sel and self.sel[0]=="layers" else None
            order=texts();pos=order.index(cur) if cur in order else -1
            after=[j for j in hs if order.index(j)>pos]
            j=(after or hs)[0];show(j)
            info.set("Dòng %d / %d có «%s»."%(hs.index(j)+1,len(hs),find.get()))
        def one():
            r=rx()
            if not r:info.set("Nhập chữ cần tìm.");return
            j=self.sel[1] if self.sel and self.sel[0]=="layers" else None
            if j is None or j>=len(self.p["layers"]) or not r.search(str(self.p["layers"][j].get("text",""))):nxt();return
            self.checkpoint();l=self.p["layers"][j];l["text"]=r.sub(lambda m:repl.get(),str(l.get("text","")));self.dirty=True;self.refresh()
            self._autosave_soon() if callable(getattr(self,"_autosave_soon",None)) else None
            nxt()
        def every():
            r=rx()
            if not r:info.set("Nhập chữ cần tìm.");return
            hs=hits()
            if not hs:info.set("Không tìm thấy.");return
            self.checkpoint();n=0
            for j in hs:
                l=self.p["layers"][j];new,k=r.subn(lambda m:repl.get(),str(l.get("text","")));l["text"]=new;n+=k
            self.dirty=True;self.refresh()
            self._autosave_soon() if callable(getattr(self,"_autosave_soon",None)) else None
            info.set("Đã thay %d chỗ trong %d dòng. Ctrl+Z để hoàn tác."%(n,len(hs)))
        self._fr_api=dict(find=find,repl=repl,case=case,info=info,next=nxt,one=one,all=every)
        b=tk.Frame(w,bg=BG);b.pack(fill="x",padx=14,pady=(10,12))
        self._button(b,"Tìm tiếp",nxt).pack(side="left")
        self._button(b,"Thay",one).pack(side="left",padx=6)
        self._button(b,"Thay tất cả",every,accent=True).pack(side="left")
        edit_ask.place_over_app(w,self)
        return w
    def import_pieces(self):
        if self._export_lock():return
        d=filedialog.askdirectory(parent=self,title="Chọn thư mục kết quả của Lồng tiếng (có placements.json và clips/)")
        if not d:return
        try:
            import edit_align
            a,t=edit_align.load_pieces(d)
        except Exception as e:return self.err(e)
        fresh=bool(self._voices() or self._subs());bak=self._backup_project() if fresh else None
        self.checkpoint()
        if fresh:                                         # nhap lan nua = giong moi thay giong + phu de cu (giu video), ban cu luu tu dong
            self.p["audio"]=[x for x in self.p["audio"] if x.get("role")!="voice"];self.p["layers"]=[l for l in self.p["layers"] if not core.is_sub_line(l)]
        self.p["audio"].extend(a);self.p["layers"].extend(t);self.sel=("audio",len(self.p["audio"])-len(a));self.refresh()
        self.message.set(f"Đã nhập {len(a)} đoạn giọng và chữ từng câu"+(f" (thay giọng + phụ đề cũ; bản cũ lưu ở {bak}, hoặc Ctrl+Z)" if fresh else "")+". Thêm video nếu chưa có rồi bấm 🎯 Tự căn audio.")
    def import_cuts(self,cuts,narration=None,cues=None,bgm=None):
        """Nhan cac canh tu SmartCut thanh mot BAN DUNG MOI: hang Video (video goc khong bi cat lai); co narration thi them giong review va tat tieng video goc.
        Edit dang co noi dung thi ban cu duoc luu tu dong (~/AutoStudioData/edit_backups) va Ctrl+Z lay lai duoc - khong noi tiep, khong chong len ban cu."""
        if self.rendering or self.aligning or self.scan_token:raise ValueError("Chờ việc đang chạy xong rồi mở cảnh SmartCut.")
        import edit_align
        ff=self.ff()
        clips=edit_align.cuts_to_clips(ff,cuts)
        nar=None
        if narration:
            info=core.probe(ff,narration)
            if not info["audio"] or not info["dur"]:raise ValueError("Không đọc được file giọng review.")
            nar=dict(kind="audio",path=str(narration),start=0.,end=info["dur"],raw=info["dur"],gain=1.,speed=1.,pitch=False,role="voice",label=Path(narration).name)
        bgm_lay=[]
        if bgm and bgm.get("path"):                              # nhac nen cua SmartCut: lap lien mach het do dai giong review (hoac het cac canh), tung doan mot thanh nhu CapCut
            binfo=core.probe(ff,bgm["path"])
            span=nar["end"] if nar else sum(core.amount(c) for c in clips)
            bgm_lay=TLm.bgm_layers(bgm["path"],binfo["dur"],span,bgm.get("vol",.12))
        fresh=self.has_content();bak=self._backup_project() if fresh else None
        self.checkpoint()
        if fresh:self._reset_data()                                # ban dung MOI (giu khung hinh / FPS dang chon); ban cu da luu o tren
        self.p["clips"].extend(clips)
        if nar:
            self.p["audio"].append(nar);self.p["source_gain"]=0.
        self.p["audio"].extend(bgm_lay)
        if cues:self.cue_layers(cues)
        self.sel=("clips",len(self.p["clips"])-len(clips));self.refresh()
        if fresh:self.res.set(self.p["size"]);self.fps.set(str(self.p["fps"]));self._auto_zoom()
        self.message.set(f"Đã nhận {len(clips)} cảnh từ SmartCut"+(" cùng giọng review (tiếng video gốc đã tắt)" if nar else "")+(f", nhạc nền ({len(bgm_lay)} đoạn lặp)" if bgm_lay else "")+(f" và {len(cues)} dòng phụ đề tự động" if cues else "")+". Video gốc không bị cắt lại; chỉnh tiếp (cỡ chữ, độ mờ, vị trí) hoặc bấm Xuất MP4."+(f" Đây là bản dựng MỚI: bản cũ đã lưu ở {bak}, hoặc bấm Ctrl+Z để lấy lại." if fresh and bak else " Đây là bản dựng MỚI; bấm Ctrl+Z để lấy lại bản cũ." if fresh else ""))
        return True
    def add_bgm(self):
        """＋ Lớp → Thêm nhạc nền tự tạo: chọn mẫu + âm lượng, lặp liền mạch hết bản dựng (từng đoạn một thanh, nghe / kéo được như CapCut)."""
        if self.rendering or self.aligning or self.scan_token is not None:return self.err("Chờ việc đang chạy xong rồi thêm nhạc nền.")
        if not self.p["clips"]:return self.err("Thêm video trước rồi mới thêm nhạc nền.")
        try:
            from smartcut import bgm
        except Exception as e:return self.err("Không nạp được bộ tạo nhạc nền: "+str(e))
        top=tk.Toplevel(self);top.title("Thêm nhạc nền");top.configure(bg=BG);top.transient(self.winfo_toplevel());top.resizable(False,False)
        kind=tk.StringVar(value=bgm.LABELS[bgm.KINDS[0]]);vol=tk.StringVar(value="12")
        tk.Label(top,text="Nhạc tự tạo bằng mã, miễn bản quyền, lặp liền mạch hết bản dựng.",bg=BG,fg=MUTED,font=FONTS).grid(row=0,column=0,columnspan=2,padx=14,pady=(12,6),sticky="w")
        tk.Label(top,text="Mẫu nhạc",bg=BG,fg=WHITE,font=FONT).grid(row=1,column=0,padx=14,pady=4,sticky="w")
        ttk.Combobox(top,textvariable=kind,values=[bgm.LABELS[k] for k in bgm.KINDS],state="readonly",width=34).grid(row=1,column=1,padx=(0,14),pady=4)
        tk.Label(top,text="Âm lượng (%) — nên 10–15",bg=BG,fg=WHITE,font=FONT).grid(row=2,column=0,padx=14,pady=4,sticky="w")
        ttk.Spinbox(top,from_=1,to=100,width=6,textvariable=vol).grid(row=2,column=1,padx=(0,14),pady=4,sticky="w")
        res={}
        def ok():
            try:v=float(str(vol.get()).replace(",","."))/100
            except ValueError:return messagebox.showwarning("Nhạc nền","Âm lượng nhập số từ 1 đến 100.",parent=top)
            res["kind"]=next((k for k in bgm.KINDS if bgm.LABELS[k]==kind.get()),bgm.KINDS[0]);res["vol"]=core.clamp(v,.01,1.);top.destroy()
        bar=tk.Frame(top,bg=BG);bar.grid(row=3,column=0,columnspan=2,pady=(8,12))
        self._button(bar,"Thêm",ok,accent=True).pack(side="left",padx=4);self._button(bar,"Hủy",top.destroy).pack(side="left",padx=4)
        edit_ask.place_over_app(top,self);top.grab_set();self.wait_window(top)
        if not res:return
        try:
            ff=self.ff()
            self.message.set("Đang tạo nhạc nền…");self.update_idletasks()
            path=bgm.make_file(res["kind"],os.path.join(os.path.expanduser("~"),"SmartCutData","bgm"))
            lay=TLm.bgm_layers(path,core.probe(ff,path)["dur"],core.length(self.p),res["vol"])
            if not lay:raise ValueError("Bản dựng chưa có độ dài.")
        except Exception as e:return self.err(e)
        self.checkpoint();self.p["audio"].extend(lay);self.sel=("audio",len(self.p["audio"])-len(lay));self.refresh()
        self.message.set(f"Đã thêm nhạc nền «{bgm.LABELS[res['kind']].split(' — ')[0]}» {round(res['vol']*100)}% ({len(lay)} đoạn lặp). Chỉnh âm lượng ở nút 🎚 Âm lượng.")
    _MIX_ROWS=(("source","Tiếng video gốc"),("voice","Giọng đọc (TTS / review)"),("bgm","Nhạc nền"),("other","Âm thanh khác"))
    def _mix_get(self,key):
        return self.p.get("source_gain",.25) if key=="source" else TLm.group_gain(self.p,key)
    def _mix_set(self,key,value):
        if key=="source":self.p["source_gain"]=core.clamp(value,0,core.VOICE_GAIN_MAX)
        else:TLm.set_group_gain(self.p,key,value)
    def open_mixer(self):
        """🎚 Âm lượng: thanh kéo riêng cho tiếng video gốc, giọng TTS / review, nhạc nền, âm thanh khác (đến 630% với tiếng gốc và giọng đọc). Đổi là nghe ngay khi đang phát."""
        if self._export_lock():return
        old=getattr(self,"_mixer",None)
        if old is not None:
            try:
                if old.winfo_exists():old.lift();return
            except tk.TclError:pass
        top=self._mixer=tk.Toplevel(self);top.title("Âm lượng");top.configure(bg=BG);top.transient(self.winfo_toplevel());top.resizable(False,False)
        tk.Label(top,text="Kéo để chỉnh. 100% = nguyên gốc, 0% = tắt tiếng. Đổi cho cả nhóm; từng câu chỉnh riêng ở bảng thuộc tính.",bg=BG,fg=MUTED,font=FONTS,wraplength=420,justify="left").grid(row=0,column=0,columnspan=3,padx=14,pady=(12,6),sticky="w")
        state={"cp":False,"job":None}
        def restart():
            state["job"]=None
            if self.play_start is not None or self.play_token is not None:    # dang phat: tron lai tieng voi am luong moi roi phat tiep tu cho cu
                self.on_hide();self.toggle_play()
        for n,(key,name) in enumerate(self._MIX_ROWS,1):
            cur=self._mix_get(key)
            tk.Label(top,text=name,bg=BG,fg=WHITE if cur is not None else MUTED,font=FONT,anchor="w",width=24).grid(row=n,column=0,padx=(14,6),pady=5,sticky="w")
            var=tk.DoubleVar(value=100*(cur if cur is not None else 1.));lab=tk.Label(top,text="—" if cur is None else f"{round(var.get())}%",bg=BG,fg=MINT,font=FONTB,width=6)
            def change(v,key=key,var=var,lab=lab):
                if not state["cp"]:self.checkpoint();state["cp"]=True
                x=round(float(v));lab.configure(text=f"{x}%");self._mix_set(key,x/100)
                if state["job"]:self.after_cancel(state["job"])
                state["job"]=self.after(300,restart)
            sc=SeekBar(top,from_=0,to=round(100 * core.VOICE_GAIN_MAX) if key in ("source","voice") else 200,variable=var,command=change,length=230,height=28)
            sc.grid(row=n,column=1,padx=4,pady=5);lab.grid(row=n,column=2,padx=(4,14),pady=5)
            if cur is None:sc.state(["disabled"])
            sc.bind("<ButtonRelease-1>",lambda e:state.update(cp=False),add="+")
        self._button(top,"Đóng",top.destroy).grid(row=len(self._MIX_ROWS)+1,column=0,columnspan=3,pady=(6,12))
        edit_ask.place_over_app(top,self)
    def auto_build(self):
        """✨ Tự dựng: giọng TTS + video gốc đang có trong Edit (hoặc chọn trong hộp) -> SmartCut chọn cảnh khớp lời -> bản dựng hoàn chỉnh (edit_autoedit_ui)."""
        import edit_autoedit_ui
        return edit_autoedit_ui.start(self)
    def _ask_subs(self,what,hw,note=""):
        """Hop «Phu de tu dong» kieu CapCut: dau hop co bieu tuong, o chon ngon ngu dang nut bam (mac dinh Tu nhan dien, nho lan truoc), dong may chay, nut Tao phu de.
        Tra ve ma ngon ngu ('' = tu nhan dien), None neu huy."""
        import edit_autosub as S
        card=T.mix(PANEL,"#ffffff",.045);line=T.mix(PANEL,"#ffffff",.10)
        top=tk.Toplevel(self);top.title("Phụ đề tự động");top.configure(bg=PANEL);top.transient(self.winfo_toplevel());top.resizable(False,False)
        T.dark_titlebar(top)
        body=tk.Frame(top,bg=PANEL);body.pack(fill="both",padx=22,pady=(20,18))
        head=tk.Frame(body,bg=PANEL);head.pack(fill="x")
        badge=tk.Canvas(head,width=46,height=46,bg=PANEL,highlightthickness=0);badge.pack(side="left")
        T.rrect(badge,0,0,46,46,13,fill=T.mix(PANEL,MINT,.20),outline="")
        if not edit_icons.draw(badge,"cc",23,23,28,MINT):badge.create_text(23,23,text="CC",fill=MINT,font=FONTB)
        titles=tk.Frame(head,bg=PANEL);titles.pack(side="left",padx=(14,0))
        tk.Label(titles,text="Phụ đề tự động",bg=PANEL,fg=WHITE,font=(UI,15,"bold")).pack(anchor="w")
        tk.Label(titles,text="Nghe "+what+" rồi tạo các dòng chữ",bg=PANEL,fg=MUTED,font=FONTS).pack(anchor="w",pady=(1,0))
        tk.Label(body,text="Ngôn ngữ người nói",bg=PANEL,fg=WHITE,font=FONTB).pack(anchor="w",pady=(18,8))
        codes=[c for c,_ in S.LANGS]
        picked=str(self._load_pref("sub_lang","") or "")
        if picked not in codes:picked=""
        state={"lang":picked};chips={};main=codes[:8];rest=codes[8:]
        grid=tk.Frame(body,bg=PANEL);grid.pack(fill="x")
        def paint():
            for code,btn in chips.items():
                btn.configure(kind="cyan" if code==state["lang"] else "tog")
            more.configure(text=(S.lang_label(state["lang"]) if state["lang"] in rest else "Khác")+"  ▾",kind="cyan" if state["lang"] in rest else "tog")
        def pick(code):
            state["lang"]=code;paint()
        for i,code in enumerate(main):
            text="✦ "+S.lang_label(code) if not code else S.lang_label(code).replace("Tiếng ","") if code!="vi" else "Tiếng Việt"
            chips[code]=T.Btn(grid,text,lambda c=code:pick(c),kind="tog",padx=10,pady=8,font=FONTB,minwidth=118)
            chips[code].grid(row=i//4,column=i%4,padx=(0,8),pady=(0,8),sticky="ew")
        menu=tk.Menu(top,tearoff=False,bg=PANEL2,fg=WHITE,activebackground=MINT,activeforeground="#04141a",relief="flat",bd=0,font=FONT)
        for code in rest:menu.add_command(label=S.lang_label(code),command=lambda c=code:pick(c))
        more=T.Btn(grid,"Khác  ▾",lambda:self._popup(menu,more),kind="tog",padx=10,pady=8,font=FONTB,minwidth=118)
        more.grid(row=len(main)//4,column=len(main)%4,padx=(0,8),pady=(0,8),sticky="ew")
        tk.Label(body,text="Video mở đầu bằng nhạc, hoặc tự nhận diện bị sai, thì chọn hẳn ngôn ngữ.",bg=PANEL,fg=MUTED,font=FONTS).pack(anchor="w")
        info=tk.Frame(body,bg=card,highlightthickness=1,highlightbackground=line);info.pack(fill="x",pady=(14,0))
        rows=[("Chạy bằng",hw),("Phụ đề cũ","Giữ nguyên, Ctrl+Z để bỏ phụ đề mới")]+([("Lưu ý",note)] if note else [])
        for r,(k,v) in enumerate(rows):
            tk.Label(info,text=k,bg=card,fg=MUTED,font=FONTS).grid(row=r,column=0,sticky="nw",padx=(12,14),pady=(9 if r==0 else 2,9 if r==len(rows)-1 else 2))
            tk.Label(info,text=v,bg=card,fg=WHITE,font=FONTS,justify="left",wraplength=390).grid(row=r,column=1,sticky="w",padx=(0,12),pady=(9 if r==0 else 2,9 if r==len(rows)-1 else 2))
        res=[]
        def ok(_=None):
            res.append(state["lang"]);top.destroy()
        bar=tk.Frame(body,bg=PANEL);bar.pack(fill="x",pady=(18,0))
        go=T.Btn(bar,"Tạo phụ đề",ok,kind="cyan",padx=26,pady=9,font=FONTB,icon="sparkles");go.pack(side="right")
        T.Btn(bar,"Hủy",top.destroy,kind="tog",padx=20,pady=9,font=FONTB).pack(side="right",padx=(0,10))
        paint()
        top.bind("<Return>",ok);top.bind("<Escape>",lambda _=None:top.destroy())
        top._go,top._pick=go,pick                                   # cho kiem thu bam thu
        edit_ask.place_over_app(top,self);top.grab_set();top.focus_set();self.wait_window(top)
        if not res:return None
        self._save_pref("sub_lang",res[0])
        return res[0]
    def auto_subs(self):
        """Nghe loi noi -> lop chu. Dang chon mot lop audio thi lay theo audio do (giong cua ban); khong thi lay tieng cua cac clip tren hang Video.
        Mac dinh nghe bang GPU (card NVIDIA: tu tai thu vien CUDA mot lan, khong can cai CUDA); khong co / loi GPU thi tu chuyen CPU.
        Phu de moi trung gio voi phu de cu thi xep len ranh tren, khong xoa / de phu de cu. Moc vao / ra can sat theo song am.
        Dung co 'aligning' lam co 'dang co viec nen' de khoa xuat / dong / mo ban khac trong luc nghe."""
        if self.rendering or self.scan_token or self.aligning:return self.err("Chờ việc đang chạy xong rồi tạo phụ đề.")
        layer=None
        if self.sel and self.sel[0]=="audio":layer=dict(self.p["audio"][self.sel[1]])
        elif not self.p["clips"]:return self.err("Thêm video (hoặc chọn một lớp audio) trước rồi tạo phụ đề.")
        try:
            ff=self.ff()
            from smartcut import asr
            import edit_autosub
        except Exception as e:return self.err(e)
        if not asr.have():return self.err("Chưa có thư viện nghe giọng (faster-whisper) trong bản cài này nên chưa tạo được phụ đề tự động.")
        try:nvidia=bool(asr.has_nvidia())
        except Exception:nvidia=False
        want="large-v3" if nvidia else "medium"
        model,ready=edit_autosub.pick_model(asr,want)
        what=f"audio «{Path(layer['path']).name[:40]}»" if layer else f"tiếng của {len(self.p['clips'])} clip trên hàng Video"
        hw="GPU (card NVIDIA" + ("" if asr.cuda_libs_ok() else "; tự tải thư viện GPU ~1 GB một lần") + ")" if nvidia else "CPU (không thấy card NVIDIA)"
        lang=self._ask_subs(what,hw,"" if ready or nvidia else f"Lần đầu phải tải mô hình nghe giọng «{model}» (cần internet, vài trăm MB đến ~1,5 GB).")
        if lang is None:return
        self.on_hide()
        self.aligning=True;clips=copy.deepcopy(self.p["clips"])
        self.cancel=threading.Event();token=self.cancel
        self.stop_btn.configure(state="normal",text="Hủy phụ đề");self.stop_btn.pack(side="right",padx=2);self.align_button.configure(state="disabled")
        self.message.set("Phụ đề tự động: đang chuẩn bị…");self._bar_show("Phụ đề tự động");self.update_idletasks()
        def say(text,pct=None):
            self.q.put(("status","Phụ đề tự động: "+text+("  %d%%"%int(pct) if isinstance(pct,(int,float)) and pct>=0 else "")))
        heard=[]
        def work():
            try:
                m=model
                if nvidia:
                    import edit_autoedit_ui
                    edit_autoedit_ui.ensure_cuda(say,token)                       # card NVIDIA: thu vien GPU + large-v3 (mot lan)
                    m,_=edit_autosub.pick_model(asr,"large-v3" if asr.on_gpu() else "medium")
                if token.is_set():raise RuntimeError("Đã dừng")
                dev,why=asr.hw_badge(m)
                tag="[GPU] " if dev=="GPU" else "[CPU: %s] "%(why or "không rõ")
                tr=edit_autosub.make_transcriber(asr,m,lambda f:self.q.put(("status","Phụ đề tự động: %sđang nghe %d%%"%(tag,int(f*100)))),token.is_set,lang=lang,heard=heard)
                if layer:cues=edit_autosub.layer_cues(ff,layer,tr,token.is_set)
                else:cues,_=edit_autosub.auto_cues(ff,clips,tr,token.is_set)
                res=cues
            except Exception as e:res=e
            said=""
            if heard:said=("nhận ra " if not lang else "")+edit_autosub.lang_label(heard[0])
            self.q.put(("subs_done",(token,res,said)))
        threading.Thread(target=work,daemon=True).start()
    def _subs_done(self,token,res,said=""):
        self._bar_hide();self.aligning=False;self.stop_btn.pack_forget();self.stop_btn.configure(state="normal",text="Dừng xuất");self.align_button.configure(state="normal")
        if token.is_set():return self.message.set("Đã hủy tạo phụ đề; bản dựng không đổi.")
        if isinstance(res,Exception):
            self.message.set("Chưa tạo được phụ đề: "+str(res).splitlines()[0][:200]);return self.err(res)
        if not res:return self.message.set("Không nghe thấy lời nói nào để làm phụ đề (im lặng hoặc chỉ có nhạc).")
        import edit_autosub
        self.checkpoint();first=len(self.p["layers"])
        y=edit_autosub.stack_y(self.p["layers"],res,core.SUB_Y,.048)            # trung gio phu de cu -> ranh tren, khong de / xoa phu de cu
        self.cue_layers(res,y=y)
        self.sel=("layers",first);self.refresh()
        up=" (xếp lên rãnh trên, phụ đề cũ giữ nguyên)" if y<core.SUB_Y else ""
        if said:up=f" ({said})"+up
        self.message.set(f"Đã thêm {len(res)} dòng phụ đề tự động{up}. Chọn một dòng để chỉnh chữ, font, cỡ chữ, độ mờ; kéo ô xanh góc dưới để to nhỏ.")
    def _sig(self):
        return json.dumps(self.p,sort_keys=True,default=str)
    def _save_sig(self):
        """Dau van tay de tu luu: ban dung dang mo + ten / ghim / noi dung cac dong thoi gian khac."""
        tabs=self.__dict__.get("tl_tabs") or ()
        if len(tabs)<=1 and not (tabs and (tabs[0]["pinned"] or tabs[0]["name"]!=edit_tabs.BASE+" 1")):return self._sig()
        return self._sig()+json.dumps([(t["name"],t["pinned"],t["p"]) for t in tabs]+[self.__dict__.get("tl_i",0)],sort_keys=True,default=str)
    def _other_tabs_content(self):
        return any(k!=self.__dict__.get("tl_i",0) and edit_tabs.has_content(t["p"]) for k,t in enumerate(self.__dict__.get("tl_tabs") or ()))
    def auto_align(self):
        if self.rendering or self.scan_token or self.aligning:return self.err("Chờ việc đang chạy xong rồi căn.")
        import edit_align
        try:
            ff=self.ff();info=edit_align.describe(self.p)
        except Exception as e:return self.err(e)
        speed=edit_ask.ask_number(self,"Tự căn audio",
            f"Căn {info['pieces']} đoạn giọng ({info['paired']} đoạn ghép với chữ) theo video dài {info['duration']:.1f} giây.\n\n"
            "Hình chỉ bị làm chậm ở chỗ giọng dài hơn khung; giọng không đè nhau và giữ nguyên tốc độ. "
            "Video gốc không bị sửa và không dựng lại hình: chỗ nào phải làm chậm thì clip được tách ra và đặt tốc độ riêng (xong trong vài giây, như CapCut). Hình chỉ được mã hóa một lần khi bấm Xuất MP4.\n\n"
            "Tốc độ hình chậm nhất (0.1 đến 0.95; số lớn = ít làm chậm, đẩy giọng lùi nhiều hơn):",
            .1,.1,.95)
        if speed is None:return
        self.on_hide()
        self.aligning=True;sig=self._sig();p=copy.deepcopy(self.p)
        folder=str(Path.home()/"SmartCutData"/"edit_aligned")
        self.cancel=threading.Event();self.stop_btn.configure(state="normal",text="Dừng căn");self.stop_btn.pack(side="right",padx=2)
        self.align_button.configure(state="disabled")
        self.message.set("Tự căn: đang tính…");self._bar_show("Tự căn audio")
        token=self.cancel
        def work():
            try:
                res=edit_align.align(p,ff,folder,speed,0.,lambda pct,msg:self.q.put(("status","Tự căn: %s %d%%"%(msg.rstrip("… ."),pct))),token.is_set)
            except Exception as e:res=e
            self.q.put(("align_done",(sig,token,res)))
        threading.Thread(target=work,daemon=True).start()
    def _align_done(self,sig,token,res):
        self._bar_hide();self.aligning=False;self.stop_btn.pack_forget();self.stop_btn.configure(state="normal",text="Dừng xuất");self.align_button.configure(state="normal")
        if token.is_set():
            return self.message.set("Đã dừng căn; bản dựng không đổi.")
        if isinstance(res,Exception):
            self.message.set("Chưa căn được: "+str(res).splitlines()[0])
            return self.err(res)
        if sig!=self._sig():
            return self.message.set("Bản dựng đã đổi trong lúc căn nên chưa áp dụng. Bấm 🎯 Tự căn audio để căn lại.")
        new,rep=res
        self.checkpoint();self.p=new;self.sel=None;self.t=0.;self.refresh()
        if rep["stretched"]:
            msg=f"Đã căn {rep['pieces']} đoạn giọng: làm chậm hình ở {rep['stretched']} chỗ, video dài {rep['old']:.1f} → {rep['new']:.1f} giây, hình tách thành {rep['clips']} đoạn có tốc độ riêng (không dựng lại hình)."
        else:
            msg=f"Giọng đã khớp sẵn, hình không cần làm chậm ({rep['pieces']} đoạn)."
        if rep["pushed"]:msg+=f" ⚠ {rep['pushed']} câu phải lùi thêm do chạm giới hạn làm chậm."
        if rep["other_audio"]:msg+=f" {rep['other_audio']} lớp âm thanh khác giữ nguyên vị trí."
        self.message.set(msg+" Bấm Hoàn tác để quay lại.")
    def _source_key(self):
        return (self.p["size"],tuple((c["path"],c["in"],c["out"]) for c in self.p["clips"]))
    def scan_subs(self):
        if self.rendering or self.aligning:return self.err("Chờ xuất MP4 / căn audio xong trước khi dò sub.")
        if self.scan_token:
            self.scan_token.set()
            return
        if not self.p["clips"]:return self.err("Thêm video rồi chọn clip cần dò sub cứng.")
        if self.sel and self.sel[0]=="clips":
            i=self.sel[1]
        else:
            i=0;t=self.t
            for n,c in enumerate(self.p["clips"]):
                i=n;d=core.amount(c)
                if t<d:break
                t-=d
        c=self.p["clips"][i]
        if Path(c["path"]).suffix.lower() in core.PICTURE:
            return self.err("Chọn clip video, không phải ảnh tĩnh.")
        try:ff=self.ff()
        except Exception as exc:return self.err(exc)
        self.on_hide(); self.drop_suggestions(reset_message=False)
        self.scan_token=token=threading.Event()
        self.scan_button.configure(text="Dừng dò sub")
        self.message.set("Đang chuẩn bị OCR trên máy…")
        key=self._source_key();w,h=core.SIZES[self.p["size"]]
        args=(ff,c["path"],c["in"],core.amount(c),w/h,sum(core.amount(q) for q in self.p["clips"][:i]))
        def work():
            try:
                result=edit_ocr.scan(*args,notify=lambda m:self.q.put(("ocr_msg",(token,m))),cancel=token)
            except Exception as e:result=e
            self.q.put(("ocr_done",(token,key,result)))
        threading.Thread(target=work,daemon=True).start()
    def drop_suggestions(self,reset_message=True):
        self.suggestions=[];self.suggest_source=None
        self.ocrbar.pack_forget()
        if reset_message:self.message.set("Đã bỏ đề xuất. Bản dựng không thay đổi.")
        self.draw(request=False);self.draw_timeline()
    def accept_suggestions(self):
        if self._export_lock():return
        if not self.suggestions:return
        if self.suggest_source!=self._source_key():
            self.drop_suggestions(reset_message=False)
            return self.err("Clip hoặc khung hình đã đổi. Hãy dò lại.")
        count=len(self.suggestions)
        self.checkpoint(); first=len(self.p["layers"])
        self.p["layers"].extend(self.suggestions)
        self.suggestions=[];self.suggest_source=None
        self.ocrbar.pack_forget()
        self.sel=("layers",first)
        # phu de da them truoc ma chua ai keo di (van o cho mac dinh) thi dat len vung che vua them
        fresh=[t for t in self.p["layers"] if t["kind"]=="text" and t.get("sub") and (t.get("x"),t.get("y"))==(core.SUB_X,core.SUB_Y)]
        moved=core.place_on_blur(self.p["layers"],fresh) if fresh else 0
        self.refresh()
        self.message.set(f"Đã thêm {count} đoạn mờ"+(f" và đặt {moved} dòng phụ đề lên đó" if moved else "")+". Kéo chỉnh từng vùng hoặc bấm Hoàn tác.")
    def source_gain(self):
        if self._export_lock():return
        f=edit_ask.ask_number(self,"Âm gốc","Âm lượng video (0 tắt; 1 nguyên gốc; tối đa 6,3):",self.p["source_gain"],0,core.VOICE_GAIN_MAX)
        if f is not None:self.checkpoint();self.p["source_gain"]=f
    def current(self):
        return self.p[self.sel[0]][self.sel[1]] if self.sel else None
    def inspect(self):
        try:self._kf_follow()
        except Exception:pass
        o=self.current()
        data={}
        if o is None:self.ins.set("Chọn lớp trên timeline")
        elif self.sel[0]=="clips":
            self.ins.set(Path(o["path"]).name[:36]);data=dict(start=o["in"],end=o["out"],speed=core.clip_speed(o))
            ox,oy=core.clip_shift(o);data.update(zoom=f"{core.clip_zoom(o)*100:g}",ox=f"{ox*100:.1f}".rstrip("0").rstrip("."),oy=f"{oy*100:.1f}".rstrip("0").rstrip("."))
            data.update(edit_adjust.field_values(o))
            data["gain"]="%g"%round(core.clip_gain(o,self.p.get("source_gain",.25)),3)           # am luong tieng goc cua clip: rieng neu co, khong thi am luong goc chung
        else:
            self.ins.set(KINDS[o["kind"]]+(" · "+Path(o["path"]).name[:19] if "path" in o and not o.get("shape") else ""))
            data={**o,"speed":core.displayed_voice_rate(o),"adj_fi":"%g"%round(float(o.get("fi",0) or 0),2),"adj_fo":"%g"%round(float(o.get("fo",0) or 0),2)} if o["kind"]=="audio" else o
            if o.get("kind")=="image" and o.get("shape"):
                self.ins.set("Hình vẽ 2D · "+edit_shapes.IDS.get(o["shape"].get("t"),""));data={**o,**edit_shapes.field_values(o["shape"])}
        allowed=({"start","end"}|({"speed"}|({"gain"} if o.get("audio") else set()) if Path(o["path"]).suffix.lower() not in core.PICTURE else set())|({"zoom","ox","oy","sec_adj","sec_fx","sec_tr"}|set(ADJ_FIELDS) if not o.get("gap") else set())) if self.sel and self.sel[0]=="clips" else {
            "text":{"text","font","size","start","end","opacity","anim_in","anim_loop","anim_out","anim_di","anim_do"},
            "image":{"start","end","opacity","rot","anim_in","anim_loop","anim_out","anim_di","anim_do"},"video":{"start","end","opacity","rot","gain"},"blur":{"start","end","strength"},
            "audio":{"start","end","speed","gain","semitones","voice_fx","voice_eff","adj_fi","adj_fo"}}.get(data.get("kind"),set())
        if data.get("kind")=="image" and data.get("shape"):
            allowed|=set(SHP_FIELDS)
            st_=data["shape"].get("t")
            if st_!="round":allowed.discard("shp_rad")
            if st_ in edit_shapes.STROKE_ONLY:allowed-={"shp_fill2","shp_gdir"}           # duong / dau tich / net ve tay: mot mau
            if st_==edit_shapes.FREE:allowed-={"shp_t","shp_line"}                          # net ve tay: khong doi sang hinh khac, khong co vien
        if data.get("kind")=="text" and core.palette(data.get("look"))[2]:
            allowed.add("bg_round")
        ctab_on=bool(o) and self._mask_target() is not None                 # clip / anh / video chong: thanh tab kieu CapCut
        if ctab_on:
            if (self.sel[0]=="layers" or Path(o["path"]).suffix.lower() in core.PICTURE) and self.__dict__.get("_clip_tab") not in (("basic","mask","bg") if self.sel[0]=="layers" else ("basic","mask","bg","smooth","adjust","fx")):self._clip_tab="basic"
            allowed=self._clip_tab_allowed(allowed,o)
        if self._multi_valid():                             # nhieu doan: moc dau / cuoi la cua rieng tung doan nen an di
            allowed=set(allowed)-{"start","end"}
            self.ins.set(f"Đã chọn {len(self._multi['ids'])} đoạn · chỉnh cho tất cả")
        picked=self._picked_texts()
        tts_tab=bool(picked) and (self.__dict__.get("_text_tab")=="tts" or data.get("kind")!="text")      # lop chu: hai tab kieu CapCut «Văn bản» | «Đọc văn bản»
        if tts_tab:allowed=set()
        elif picked and data.get("kind")=="text":
            anim_keys={"anim_in","anim_loop","anim_out"}
            allowed={"anim_di","anim_do"} if self.__dict__.get("_text_tab")=="anim" else (allowed-anim_keys-{"anim_di","anim_do"})      # tab «Hoạt ảnh»: o bam vao / lap / ra; tab «Văn bản»: chu, kieu chu, font, co, thoi gian
        text_edit=data.get("kind")=="text" and not tts_tab and self.__dict__.get("_text_tab")!="anim"
        text_sub=self.__dict__.get("_text_sub","basic") if text_edit else "basic"
        fx_sub=text_sub!="basic"                            # tab «Bong bóng» / «Hiệu ứng»: an cac o cua tab «Cơ bản»
        if fx_sub:allowed=set()
        text=data.get("kind")=="text"                       # chu co them hoat anh rieng (kieu CapCut); anh / nhan dan dung bo goc
        for nm,combo in (self.__dict__.get("anim_combos") or {}).items():
            vals={"anim_in":(core.TEXT_ENTER,core.ENTER),"anim_loop":(core.TEXT_LOOP,core.LOOP),"anim_out":(core.TEXT_EXIT,core.EXIT)}[nm][0 if text else 1]
            try:combo.configure(values=vals)
            except (tk.TclError,AttributeError):pass
        on={id(r) for k,r in self.inspect_rows.items() if k in allowed};done=set()
        for k,r in self.inspect_rows.items():             # hang ghep doi (Bat dau|Ket thuc, Toc do|Am luong) dung chung MOT khung: hien neu MOT trong hai o duoc phep (truoc day o thu hai khong duoc phep thi an ca hang → clip video mat o Toc do)
            if id(r) in done:continue
            done.add(id(r))
            if id(r) in on:r.pack(fill="x",padx=7,pady=(1,2),before=self.rows_end)
            else:r.pack_forget()
        for key,(half,side) in self.pair_halves.items():
            if key in allowed:half.pack(side=side)
            else:half.pack_forget()
        ctab=self.__dict__.get("_clip_tab","basic") if ctab_on else None
        if ctab_on:
            self.clip_tabs.pack(fill="x",padx=7,pady=(2,2),after=self.rows_top)
            for key,lb in self.clip_tab_labels.items():
                on=key==ctab or (key=="basic" and ctab in ("mask","bg","smooth"))
                pict=Path(o["path"]).suffix.lower() in core.PICTURE
                vis=(self.sel[0]=="clips" and not (pict and key in ("audio","speed"))) or key=="basic"
                try:
                    lb.configure(fg=WHITE if on else MUTED,bg=PANEL2 if on else PANEL,text=("Video" if self.sel[0]=="clips" or o.get("kind")=="video" else "Ảnh") if key=="basic" else dict(self.CLIP_TABS)[key])
                    if vis:lb.grid()
                    else:lb.grid_remove()
                except tk.TclError:pass
            if ctab in ("basic","mask","bg","smooth"):
                self.clip_sub.pack(fill="x",padx=7,pady=(0,4),after=self.clip_tabs)
                for key,lb in self.clip_sub_labels.items():
                    try:
                        lb.configure(fg=WHITE if key==ctab else MUTED,bg=FRAME if key==ctab else PANEL2)
                        if key=="smooth" and self.sel[0]!="clips":lb.pack_forget()
                        elif not lb.winfo_manager():lb.pack(side="left",fill="x",expand=True)
                    except tk.TclError:pass
                if ctab=="basic":self.align_box.pack(fill="x",padx=10,pady=(2,4),before=self.rows_end)
                else:self.align_box.pack_forget()
                if ctab=="smooth" and self.sel[0]=="clips":
                    self.smooth_box.pack(fill="x",padx=10,pady=(2,4),after=self.clip_sub)
                    self._beauty_show(o)
                    self._filling=True
                    try:self.enh_var.set(bool(o.get("enh")));self.stab2_var.set(bool(o.get("stab")))
                    finally:self._filling=False
                else:self.smooth_box.pack_forget()
                if ctab=="bg":
                    self.bgtab_box.pack(fill="x",padx=10,pady=(2,4),after=self.clip_sub)
                    self.bgtab_hint.configure(text="Xóa nền người tự động (chạy card nếu có), xóa nền màu xanh ở dưới." if self.sel[0]=="layers" else "Tự xóa nền sau lưng người trong clip này. Bấm một kiểu nền để chạy (máy không có card thì lâu), bấm lần nữa để dừng.")
                    if self.sel[0]=="clips":self.cut_box.pack(fill="x")
                    else:self.cut_box.pack_forget()
                else:self.bgtab_box.pack_forget()
            else:
                self.clip_sub.pack_forget();self.align_box.pack_forget();self.smooth_box.pack_forget();self.bgtab_box.pack_forget()
            if ctab=="mask":
                self.mask_box.pack(fill="x",padx=10,pady=(2,4),before=self.rows_end);self._paint_mask()
            else:self.mask_box.pack_forget()
            if ctab=="fx" and self.sel[0]=="clips":
                self.canim_head.pack(fill="x",padx=10,pady=(4,4),after=self.clip_tabs)
                self.canim_box.pack(fill="x",padx=10,pady=(2,4),before=self.rows_end);self.draw_clip_anim()          # luoi o nam DUOI thanh cuong do / toc do / thoi luong
            else:self.canim_head.pack_forget();self.canim_box.pack_forget()
            if ctab=="audio" and self.sel[0]=="clips":self.clip_audio_box.pack(fill="x",padx=10,pady=(2,4),before=self.rows_end)
            else:self.clip_audio_box.pack_forget()
            if ctab=="speed" and self.sel[0]=="clips" and Path(o["path"]).suffix.lower() not in core.PICTURE:
                self.curve_box.pack(fill="x",padx=10,pady=(2,4),before=self.rows_end)
                cur=(o.get("curve_src") or {}).get("name") or ("Không" if not o.get("curve_src") else "Tùy chỉnh")
                for n,cell in self.curve_cells.items():
                    try:cell.configure(bg=MINT if n==cur else PANEL2,fg="#0b0f14" if n==cur else WHITE)
                    except tk.TclError:pass
            else:self.curve_box.pack_forget()
        else:
            self.clip_tabs.pack_forget();self.clip_sub.pack_forget();self.mask_box.pack_forget();self.curve_box.pack_forget();self.clip_audio_box.pack_forget();self.canim_box.pack_forget();self.canim_head.pack_forget()
            self.align_box.pack_forget();self.smooth_box.pack_forget();self.bgtab_box.pack_forget()
        if self.sel and self.sel[0]=="clips" and o and not o.get("gap") and ctab=="basic":
            self.xform_buttons.pack(anchor="w",padx=7,pady=(2,4),before=self.rows_end)
            self.clip_dn.set(bool(o.get("dn")));self.clip_ln.set(bool(o.get("ln")));self.clip_stab.set(bool(o.get("stab")))
        else:self.xform_buttons.pack_forget()
        if self.sel and self.sel[0]=="clips" and o and not o.get("gap") and ctab=="adjust":
            try:self.color_buttons.pack(anchor="w",padx=10,pady=(4,4),after=self.inspect_rows["sec_adj"])      # ngay duoi tieu de «MAU SAC», khoi phai cuon
            except tk.TclError:self.color_buttons.pack(anchor="w",padx=10,pady=(4,4),before=self.rows_end)
        else:self.color_buttons.pack_forget()
        try:self._paint_looks()                          # o bo loc / hieu ung / chuyen canh dang dung cua clip duoc to sang
        except Exception:pass
        if self._kf_target() is not None and (ctab in (None,"basic") or (ctab=="audio" and self.sel[0]=="clips")) and not fx_sub and not (data.get("kind")=="text" and self.__dict__.get("_text_tab") in ("anim","tts")):
            self.kf_bar.pack(fill="x",padx=7,pady=(2,4),before=self.rows_end);self._paint_kf()
        else:self.kf_bar.pack_forget()
        if self.sel and self.sel[0]=="layers" and data.get("kind") in ("image","video") and ctab in (None,"basic"):
            self.blend_btn.configure(text=edit_blend.NAMES[edit_blend.get(data)]+"  ▾")
            try:self.blend_box.pack(fill="x",padx=10,pady=(2,4),after=self.inspect_rows.get("opacity"))
            except tk.TclError:self.blend_box.pack(fill="x",padx=10,pady=(2,4),before=self.rows_end)
        else:self.blend_box.pack_forget()
        if data.get("kind")=="video" and self.sel and self.sel[0]=="layers" and ctab=="bg":
            self.ck_var.set(data.get("ck") or "Không");self.ck_sim.set(float(data.get("ck_sim",.14)))
            self.layer_tools.pack(fill="x",padx=7,pady=(2,4),before=self.rows_end)
        else:self.layer_tools.pack_forget()
        if self.sel and self.sel[0]=="layers" and data.get("kind") in ("image","video") and not data.get("shape") and ctab=="bg":
            self.bg_tools.pack(anchor="w",padx=7,pady=(2,4),before=self.rows_end)
        else:self.bg_tools.pack_forget()
        if data.get("kind")=="audio":
            sp=self.inspect_rows.get("speed")
            try:self.pitch_control.pack(anchor="w",padx=17,pady=(0,3),after=sp)            # ngay duoi Toc do, nhu CapCut
            except tk.TclError:self.pitch_control.pack(anchor="w",padx=7,pady=2,before=self.rows_end)
            self.voice_buttons.pack(anchor="w",padx=7,pady=(2,4),before=self.rows_end)
        else:
            self.pitch_control.pack_forget();self.voice_buttons.pack_forget()
        tabs=self.__dict__.get("text_tabs")
        if picked and tabs is not None:
            tabs.pack(fill="x",padx=7,pady=(2,4),after=self.rows_top)
            cur_tab="tts" if tts_tab else (self.__dict__.get("_text_tab") if self.__dict__.get("_text_tab") in ("edit","anim") else "edit")
            for key,lb in self.text_tab_labels.items():
                on=key==cur_tab
                try:lb.configure(fg=WHITE if on else MUTED,bg=PANEL2 if on else PANEL)
                except tk.TclError:pass
        elif tabs is not None:tabs.pack_forget()
        sub=self.__dict__.get("text_sub")
        if sub is not None:
            if picked and text_edit and tabs is not None:
                sub.pack(fill="x",padx=7,pady=(0,6),after=tabs)
                for key,b in self.text_sub_btns.items():
                    try:b.configure(kind="tog_on" if key==text_sub else "tog")
                    except tk.TclError:pass
            else:sub.pack_forget()
        # «Bám theo vật» nam ngay duoi cac thanh tab (de thay, khong phai cuon xuong)
        if (self.sel and self.sel[0]=="layers" and data.get("kind") in ("text","image","video","blur") and ctab in (None,"basic")
                and not (data.get("kind")=="text" and self.__dict__.get("_text_tab") in ("anim","tts"))):
            top=next((w for w in (sub,tabs,self.clip_sub,self.clip_tabs) if w is not None and w.winfo_manager()),self.rows_top)
            self.track_box.pack(anchor="w",padx=10,pady=(2,4),after=top)
        else:self.track_box.pack_forget()
        tiles=self.__dict__.get("anim_tiles")
        if tiles is not None:
            if picked and not tts_tab and self.__dict__.get("_text_tab")=="anim":
                tiles.pack(fill="x",padx=7,pady=(0,4),after=tabs if tabs is not None else self.rows_top);self._paint_anim_tiles(picked[0])
                try:self._tile_samples()
                except Exception:pass
            else:tiles.pack_forget()
        if picked and tts_tab:
            self.tts_buttons.pack(fill="x",padx=7,pady=(2,2),after=tabs if tabs is not None else self.rows_top)    # tab «Đọc văn bản»: chon 1 dong doc 1, quet nhieu dong doc het
            if not self.__dict__.get("voice_cells"):
                try:self.draw_voice_grid()
                except Exception:pass
            try:
                self.tts_read.configure(text="Chuyển thành giọng nói" if len(picked)==1 else "Chuyển %d dòng thành giọng nói"%len(picked))
                self.tts_read.pack(side="left",padx=2)
            except (tk.TclError,AttributeError):pass
            self.after_idle(self._fit_voice_grid)
        else:
            self.tts_buttons.pack_forget()
            if self.__dict__.get("tts_read") is not None:self.tts_read.pack_forget()
        if text_edit:
            boxes={"basic":self.palette_box,"bubble":self.bub_box,"fx":self.fx_box}
            box=boxes.get(text_sub,self.palette_box)
            for other in boxes.values():
                if other is not box:other.pack_forget()
            row=self.inspect_rows.get("size")
            try:
                if fx_sub:box.pack(fill="x",padx=7,pady=(2,4),before=self.rows_end)
                else:box.pack(fill="x",padx=7,pady=(2,4),after=row)          # CatCut: Nội dung -> Phông chữ -> Cỡ chữ -> Kiểu chữ
            except tk.TclError:box.pack(fill="x",padx=7,pady=(2,0),before=self.rows_end)
            self._paint_txs()
            self.all_button.pack(side="left",padx=2,before=self.more)
        else:
            self.palette_box.pack_forget();self.fx_box.pack_forget();self.bub_box.pack_forget();self.all_button.pack_forget()
        self.apply_button.configure(state="normal" if o else "disabled")
        m=self._new_menu()
        if data.get("kind")=="text":
            m.add_command(label="Thêm font TTF/OTF…",command=self.custom_font)
            m.add_command(label="Áp cả font, vị trí và cỡ chữ",command=self.style_all)
        if self.sel and self.sel[0]=="clips":
            m.add_command(label="Đưa clip trước",command=lambda:self.reorder(-1))
            m.add_command(label="Đưa clip sau",command=lambda:self.reorder(1))
        if o:
            m.add_command(label="Sao chép thuộc tính  (Ctrl+Shift+C)",command=self.copy_attrs)
            m.add_command(label="Dán thuộc tính  (Ctrl+Shift+V)",command=self.paste_attrs)
            m.add_command(label="Xóa lớp/clip",command=self.remove)
        self.more.configure(state="normal" if o else "disabled")
        previous=getattr(self,"_active_menu",None);self._active_menu=m;self._more_menu=m
        if previous:previous.destroy()
        for k,v in self.fields.items():
            value=data.get(k,"")
            v.set(round(value,3) if isinstance(value,float) else value)
            if k in ("anim_di","anim_do"):v.set("%g"%round(float(data.get("anim_dur_in" if k=="anim_di" else "anim_dur_out",.5 if k=="anim_di" else .4) or .5),2));continue
            if k.startswith("anim_") and not v.get():v.set("Không")
            if k=="voice_fx" and v.get() not in core.VOICE_CHOICES:v.set("Không")
            if k=="voice_eff" and v.get() not in core.VOICE_EFFECT_CHOICES:v.set("Không")
            if k=="size":v.set(f"{float(value)*100:g}" if isinstance(value,(int,float)) else "")
            if k=="opacity":v.set(f"{core.opacity(data)*100:g}")
            if k=="semitones":v.set(str(round(float(value or 0),2)).rstrip("0").rstrip(".") if value not in ("",None) else "0")
        self.pitch.set(bool(data.get("pitch")))
        gl=self.gloss.get("gain")
        if gl is not None:gl.hi=2. if data.get("kind")=="video" else float(core.VOICE_GAIN_MAX);gl._draw()
        self._fill_speed_buttons("voice" if data.get("kind")=="audio" else "clip");self._paint_speed()
        self._filling=True
        try:
            for key,var in self.slide_vars.items():
                var.set(round(core.opacity(data)*100) if key=="opacity" else round(core.layer_turn(data)) if key=="rot" else
                        core.bg_round(data) if key=="bg_round" else core.clamp(data.get("strength",16),1,35))
        finally:self._filling=False
        self._text_for=(self.sel,id(o)) if o is not None and data.get("kind")=="text" and self.sel and self.sel[0]=="layers" else None      # o «Nội dung» dang chua chu cua lop nay
        self.show_preset_name();self.draw_tiles()
    def _gain_default(self):
        """Gia tri khi bam dup thanh Am luong: clip = am luong goc chung, lop giong = 100 %, video chong = tat tieng."""
        o=self.current()
        if o is None:return 1.
        if self.sel[0]=="clips":return self.p.get("source_gain",.25)
        return 1. if o.get("kind")=="audio" else 0.
    def _fill_speed_buttons(self,kind):
        """Hang nut toc do: clip hinh 0,25x...4x; lop giong 0,5x...2x (so voi toc do goc). Dung lai nut cu neu cung loai."""
        self.speed_kind=kind
        bar=self.__dict__.get("speed_bar")
        if bar is None:return
        base=self._speed_base()
        lo,hi=((min(self.SPEED_VOICE)*base,max(self.SPEED_VOICE)*base) if kind=="voice" else (core.SPEED_MIN,core.SPEED_MAX))
        bar.lo,bar.hi=float(round(lo,3)),float(round(hi,3));bar._draw()
    def _speed_base(self):
        o=self.current()
        return core.baked_voice_rate(o) if o is not None and self.sel and self.sel[0]=="audio" and o.get("kind")=="audio" else 1.
    def set_speed(self,v):
        """Bam nut toc do: dat o Toc do roi luu nhu khi go so (co hoan tac, kiem tra gioi han)."""
        if self.current() is None:return
        self.fields["speed"].set("%g"%round(v*self._speed_base(),3))
        if self.apply():self._multi_force(("speed",))
    def _speed_done(self):
        """Tha chuot tren thanh Toc do: luu nhu khi go so (mot buoc hoan tac, kiem tra gioi han)."""
        if self.current() is None:return
        if self.apply():self._multi_force(("speed",))
    def _paint_speed(self):
        """(Con lai cho tuong thich) - thanh keo tu ve lai theo o Toc do."""
        try:cur=float(str(self.fields["speed"].get()).replace(",","."))/self._speed_base()
        except (ValueError,ZeroDivisionError):cur=None
        for b,v in self.__dict__.get("speed_buttons",()):
            try:b.configure(kind="seg_on" if cur is not None and abs(cur-v)<.003 else "soft")
            except tk.TclError:pass
    def live_param(self,name):
        """Keo thanh mau / hieu ung / mo dan / thu phong cua clip: ap ngay vao clip va ve lai khung xem (ca lan keo la MOT buoc Ctrl+Z); tha chuot moi dung lai timeline."""
        if name=="size":return self.size_live()
        if self.__dict__.get("_filling") or not self.sel or self.sel[0]!="clips":return
        if self._export_lock():
            self._filling=True
            try:self.inspect()
            finally:self._filling=False
            return
        o=self.current()
        if o is None or o.get("gap"):return
        try:
            if name in ("adj_fi","adj_fo"):                      # mo dan vao + ra khong qua do dai clip: keo cai nay thi cai kia co lai
                total=core.amount(o);other="adj_fo" if name=="adj_fi" else "adj_fi"
                a=float(self.fields[name].get() or 0);b=float(self.fields[other].get() or 0)
                if a+b>total:self.fields[other].set("%g"%round(max(0.,total-a),2))
            new=copy.copy(o)
            if name in ("zoom","ox","oy"):
                num=lambda k,d:float(str(self.fields[k].get() or d).replace(",","."))
                self._set_xform(new,num("zoom","100")/100,num("ox","0")/100,num("oy","0")/100)
            else:
                edit_adjust.apply_fields(new,{k[4:]:(self.fields[k].get() if k in self.fields else "") for k in ADJ_FIELDS},core.amount(new))
        except (ValueError,KeyError,tk.TclError):return
        if new==o:return
        if not self.__dict__.get("_slide_undo"):
            self.checkpoint();self._slide_undo=True
        o.clear();o.update(new);self._multi_sync()
        if name in ("zoom","ox","oy") and o.get("kf"):
            try:self._kf_sync()
            except Exception:pass
        if name in ("zoom","ox","oy") and self.sel and self.sel[0]=="clips":self._broadcast_xform(self.sel[1])
        self.draw(request=False)
    def size_live(self):
        """Keo thanh «Cỡ chữ»: ap ngay vao lop chu (va ca bai phu de neu dang «Liên kết»), ve lai khung xem; tha chuot moi dung lai timeline."""
        if self.__dict__.get("_filling") or not self.sel or self.sel[0]!="layers" or self._export_lock(say=False):return
        o=self.current()
        if o is None or o.get("kind")!="text" or self._locked(self.sel,say=False):return
        try:v=core.clamp(float(str(self.fields["size"].get()).replace(",",".")),1,28)
        except (ValueError,tk.TclError):return
        new=round(v/100,4)
        if abs(new-o.get("size",.048))<5e-4:return
        if not self.__dict__.get("_slide_undo"):
            self.checkpoint();self._slide_undo=True
        o["size"]=new
        if self.__dict__.get("snap_link",True):core.share_sub_style(self.p["layers"],o,["size"],core.LINKED_STYLE)
        self.draw(request=False)
    def param_done(self,name):
        """Tha thanh keo: thanh clip (ap truc tiep) thi dung lai timeline; thanh khac (am luong, cao do, mo dan cua giong…) thi luu nhu bam «Lưu»."""
        if self.__dict__.get("_slide_undo"):
            self._slide_undo=False;self.refresh();return
        if not self.GLOSS[name][6]:self.apply()
    def slider_live(self,name):
        """Keo thanh Độ mờ: áp ngay vào lớp và vẽ lại khung xem (cả lần kéo chỉ tính một bước Ctrl+Z); thả chuột mới dựng lại timeline."""
        if self.__dict__.get("_filling") or not self.sel or self.sel[0]!="layers":return
        if self._export_lock():
            self._filling=True
            try:self.inspect()                                      # keo nham thanh luc dang xuat: tra thanh ve gia tri that cua lop
            finally:self._filling=False
            return
        o=self.current()
        if o is None:return
        try:value=int(round(float(self.slide_vars[name].get())))
        except (KeyError,ValueError,tk.TclError):return
        if name=="opacity":
            if o.get("kind") not in ("text","image","video") or value==round(core.opacity(o)*100):return
        elif name=="rot":
            if o.get("kind") not in ("image","video") or value==round(core.layer_turn(o)):return
        elif name=="bg_round":
            if o.get("kind")!="text" or not core.palette(o.get("look"))[2] or value==core.bg_round(o):return
        elif o.get("kind")!="blur" or value==int(o.get("strength",16)):return
        if not self.__dict__.get("_slide_undo"):
            self.checkpoint();self._slide_undo=True
        if name=="opacity":
            if value>=100:o.pop("opacity",None)
            else:o["opacity"]=round(value/100,3)
        elif name=="rot":
            if value:o["rot"]=value
            else:o.pop("rot",None)
        elif name=="bg_round":
            o["bg_round"]=value
            if getattr(self,"snap_link",True):
                core.share_sub_style(self.p["layers"],o,["bg_round"],core.LINKED_STYLE)
        else:o["strength"]=value
        if name in ("opacity","rot") and o.get("kf"):
            try:self._kf_sync()
            except Exception:pass
        self.fields[name].set(str(value))
        self.draw(request=False)
    def slider_done(self,name):
        if self.__dict__.get("_slide_undo"):
            self._slide_undo=False;self.refresh()
    def apply_font(self):
        """Picking a font must not revalidate or overwrite unrelated inspector fields."""
        if self._export_lock():return False
        layer=self.current()
        if not layer or layer.get("kind")!="text":return False
        family=self.fields["font"].get().strip() or "Arial"
        candidate=dict(layer)
        self._set_font(candidate,family)
        if candidate!=layer:
            self.checkpoint()
            layer.update(font=candidate["font"])
            if candidate.get("font_file"):layer["font_file"]=candidate["font_file"]
            else:layer.pop("font_file",None)
            if self.__dict__.get("snap_link",True):
                core.share_sub_style(self.p["layers"],layer,("font","font_file"))
            self.refresh()
        return True

    @staticmethod
    def _set_font(layer,family):
        if family==layer.get("font") and layer.get("font_file"):
            return
        layer["font"]=family
        src=edit_fonts.font_token(family,core.bundled_fonts())
        if src:layer["font_file"]=src
        else:layer.pop("font_file",None)

    def _text_changed(self,*_):
        """Chu trong o «Nội dung» vua doi (go, dan, hoan tac): hoan ~0,45 giay sau lan cuoi roi ap len khung xem + timeline."""
        job=self.__dict__.get("_text_job")
        if job:
            try:self.after_cancel(job)
            except Exception:pass
        self._text_job=self.after(450,self.live_text)
    def live_text(self):
        """Ap chu dang go len lop chu dang chon, chi ve lai khung xem + timeline (khong ve lai bang thuoc tinh nen con tro khong nhay). Go lien tuc chi la MOT buoc hoan tac (Ctrl+Z).
        Chua go gi / o trong / lop bi khoa / dang xuat: khong lam gi (bam «Lưu» van ap day du nhu cu)."""
        job=self.__dict__.get("_text_job")
        if job:
            try:self.after_cancel(job)
            except Exception:pass
            self._text_job=None
        o=self.current() if self.sel else None
        if o is None or self.sel[0]!="layers" or o.get("kind")!="text" or self._export_lock(say=False) or self._locked(self.sel,say=False):return False
        if self.__dict__.get("_text_for")!=(self.sel,id(o)):return False        # o chua nap chu cua lop nay (vua doi lop chon): khong de chu lop cu de len lop moi
        box=self.__dict__.get("text_box")
        new=box.value() if box is not None else self.fields["text"].get()
        if new==o.get("text") or not new.strip():return False
        now=time.monotonic();key=(self.sel,id(o))
        if self.__dict__.get("_live_text_key")!=key or now-self.__dict__.get("_live_text_at",0.)>6.:self.checkpoint()
        self._live_text_key=key;self._live_text_at=now
        o["text"]=new;self.dirty=True
        self.draw();self.draw_timeline()
        soon=getattr(self,"_autosave_soon",None)
        if callable(soon):
            try:soon()                                   # sua chu o bang ben phai: tu luu luon (khong can bam «Lưu»)
            except Exception:pass
        return True
    def apply(self):
        if self._export_lock():return False
        old=self.current()
        if old is None:return False
        o=copy.copy(old)
        try:
            if self.sel[0]=="clips":
                a=float(self.fields["start"].get());b=float(self.fields["end"].get())
                if not (0<=a<b<=o["max"]+.001 and b-a>=.04):raise ValueError("Mốc cắt phải nằm trong thời lượng tệp.")
                o.update({"in":a,"out":b})
                if Path(o["path"]).suffix.lower() not in core.PICTURE:
                    sp=float(str(self.fields["speed"].get() or "1").replace(",","."))
                    if not core.SPEED_MIN<=sp<=core.SPEED_MAX:raise ValueError("Tốc độ clip hình từ %g đến %g× (1 = nguyên gốc)."%(core.SPEED_MIN,core.SPEED_MAX))
                    if abs(sp-1)<.0005:o.pop("speed",None)
                    else:o["speed"]=round(sp,4)
                    if (b-a)/sp<.04:raise ValueError("Clip sau khi đổi tốc độ quá ngắn (dưới 0,04 giây).")
                    if o.get("audio") and "gain" in self.fields:                      # am luong rieng cua clip (bang am luong goc chung thi bo khoa, clip theo am luong chung)
                        base=self.p.get("source_gain",.25)
                        try:vg=float(str(self.fields["gain"].get() or "%g"%base).replace(",","."))
                        except ValueError:raise ValueError("Âm lượng clip phải là số.")
                        if not 0<=vg<=core.VOICE_GAIN_MAX:raise ValueError("Âm lượng clip từ 0 (tắt tiếng) đến %g× (1 = nguyên gốc)."%core.VOICE_GAIN_MAX)
                        if abs(vg-base)<.0005 and not edit_keyframes.keyed(o,"gain"):o.pop("gain",None)
                        else:o["gain"]=round(vg,3)
                if not o.get("gap"):
                    num=lambda k,d:float(str(self.fields[k].get() or d).replace(",","."))
                    z=num("zoom","100")/100
                    if not core.ZOOM_MIN<=z<=core.ZOOM_MAX:raise ValueError("Thu phóng hình từ %g đến %g (%%, 100 = vừa khung)."%(core.ZOOM_MIN*100,core.ZOOM_MAX*100))
                    ox,oy=num("ox","0")/100,num("oy","0")/100
                    if not (-1<=ox<=1 and -1<=oy<=1):raise ValueError("Độ lệch hình từ −100 đến 100 (% chiều rộng / cao khung hình, 0 = giữa khung).")
                    self._set_xform(o,z,ox,oy)
                    edit_adjust.apply_fields(o,{k[4:]:(self.fields[k].get() if k in self.fields else "") for k in ADJ_FIELDS},core.amount(o))      # chinh mau / bo loc / mo dan / xoay (kiem tra va ghi vao clip)
            else:
                a=float(self.fields["start"].get());b=float(self.fields["end"].get())
                if not 0<=a<b:raise ValueError("Mốc kết thúc phải lớn hơn mốc bắt đầu.")
                o.update(start=a,end=b)
                if o["kind"] in ("text","image"):
                    for k in ("anim_in","anim_loop","anim_out"):
                        v=self.fields[k].get() or "Không"
                        if v=="Không":o.pop(k,None)
                        else:o[k]=v
                    for k,dk,dv in (("anim_di","anim_dur_in",.5),("anim_do","anim_dur_out",.4)):      # thoi luong hoat anh vao / ra (kieu CapCut «Thời lượng»): nhanh / cham
                        raw=str(self.fields[k].get() or "").replace(",",".").rstrip("s")
                        if not raw:continue
                        v=core.clamp(float(raw),.1,3)
                        if abs(v-dv)<.004:o.pop(dk,None)
                        else:o[dk]=round(v,3)
                if o["kind"]=="image" and o.get("shape"):                      # hinh ve 2D: kiem tra o nhap, ve lai PNG dung kich thuoc hop
                    o["shape"]=edit_shapes.apply_fields(o["shape"],{k[4:]:(self.fields[k].get() if k in self.fields else "") for k in SHP_FIELDS})
                    W,H=core.SIZES[self.p["size"]];o["path"]=edit_shapes.ready(o["shape"],*core.rect(o,W,H,False)[2:],H)
                if o["kind"] in ("text","image","video"):
                    op=float(str(self.fields["opacity"].get() or "100").replace(",","."))
                    if not 0<=op<=100:raise ValueError("Độ mờ từ 0 đến 100 (100 = rõ hẳn, 0 = trong suốt).")
                    if op>=99.5:o.pop("opacity",None)
                    elif abs(op/100-core.opacity(old))>.004:o["opacity"]=round(op/100,3)
                if o["kind"]=="text":
                    sz=float(str(self.fields["size"].get() or "4.8").replace(",","."))
                    if not 1<=sz<=28:raise ValueError("Cỡ chữ từ 1 đến 28 (% chiều cao khung hình).")
                    if abs(sz-old.get("size",.048)*100)>.05:o["size"]=round(sz/100,4)
                    editor=self.__dict__.get("text_box")
                    o.update(text=editor.value() if editor is not None else self.fields["text"].get(),look=self.fields["look"].get() or core.LOOKS[0])
                    self._set_font(o,self.fields["font"].get().strip() or "Arial")
                if o["kind"]=="audio":
                    speed=core.relative_voice_rate(o,self.fields["speed"].get());gain=float(str(self.fields["gain"].get()).replace(",","."))
                    if not 0<=gain<=core.VOICE_GAIN_MAX:raise ValueError("Âm lượng 0–6,3×.")
                    if speed!=o["speed"] and abs(b-a-o["raw"]/o["speed"])<.04:o["end"]=a+o["raw"]/speed
                    o.update(speed=speed,gain=gain,pitch=self.pitch.get())
                    st=float(str(self.fields["semitones"].get() or "0").replace(",","."))
                    if not -12<=st<=12:raise ValueError("Cao độ từ −12 đến +12 nửa cung (0 = giữ nguyên).")
                    if abs(st)>=.01:o["semitones"]=round(st,2)
                    else:o.pop("semitones",None)
                    fx=self.fields["voice_fx"].get()
                    if fx in core.VOICE_CHOICES[1:]:o["voice_fx"]=fx
                    else:o.pop("voice_fx",None)
                    ef=self.fields["voice_eff"].get() if "voice_eff" in self.fields else "Không"
                    if ef in core.VOICE_EFFECT_CHOICES[1:]:o["voice_eff"]=ef
                    else:o.pop("voice_eff",None)
                    fades=[]
                    for k,label in (("adj_fi","Mờ dần vào"),("adj_fo","Mờ dần ra")):
                        try:fv=float(str(self.fields[k].get() or "0").replace(",","."))
                        except ValueError:raise ValueError(label+" phải là số (giây).")
                        if not 0<=fv<=edit_adjust.FADE_MAX:raise ValueError(label+" từ 0 đến %g giây."%edit_adjust.FADE_MAX)
                        fades.append(fv if fv>=.05 else 0.)
                    if sum(fades)>o["end"]-o["start"]+1e-6:raise ValueError("Mờ dần vào + ra (%g + %g giây) dài hơn lớp âm thanh (%.2f giây)."%(fades[0],fades[1],o["end"]-o["start"]))
                    for k,fv in zip(("fi","fo"),fades):
                        if fv:o[k]=round(fv,2)
                        else:o.pop(k,None)
                if o["kind"]=="video":
                    vg=float(str(self.fields["gain"].get() or "0").replace(",","."))
                    if not 0<=vg<=2:raise ValueError("Âm lượng video chồng từ 0 (tắt tiếng) đến 2.")
                    o["gain"]=vg
                if o["kind"]=="blur":
                    o["strength"]=round(core.clamp(int(self.fields["strength"].get()),1,35))
            if o!=old:
                self.checkpoint();self.p[self.sel[0]][self.sel[1]]=o
                try:self._kf_sync()                         # doi tuong co khung hinh chinh: luu gia tri moi vao diem o vach phat
                except Exception:pass
                # phu de: doi font / hieu ung mot dong thi ca cac dong phu de con lai doi theo (chu them tay sau do chinh rieng)
                shared=core.share_sub_style(self.p["layers"],o,[k for k in core.LINKED_STYLE if o.get(k)!=old.get(k)],core.LINKED_STYLE) if self.__dict__.get("snap_link",True) and self.sel[0]=="layers" and o.get("kind")=="text" else 0
                self.refresh();self._autosave_soon()
                if shared:self.message.set(f"Liên kết BẬT: đã áp font / cỡ chữ / hiệu ứng / kiểu cho cả {shared+1} dòng phụ đề. Bấm ~ để tắt; chữ thêm tay vẫn chỉnh riêng.")
            return True
        except Exception as e:self.err(e);return False
    def _auto_apply(self):
        """Roi khoi o go so / chu: ap ngay neu da doi (mot buoc Ctrl+Z), khong doi thi thoi."""
        if self.__dict__.get("_filling") or self.current() is None:return
        try:
            if not self.winfo_exists():return
        except tk.TclError:return
        self.apply()
    def _sync_ratio(self):
        """Ghi lai ti le khung hinh o nut duoi trinh phat (ca cua so tach roi) va dong thong tin tieu de."""
        txt=core.ratio_label(self.p["size"])
        for b in list(self.__dict__.get("_ratio_btns",[])):
            try:b.configure(text=txt+"  ▾")
            except tk.TclError:self._ratio_btns.remove(b)
        self.frame_info.configure(text=f"{txt} · {self.p['size']} · {self.p['fps']} fps")
    def _ratio_popup(self,button):
        m=self._new_menu();cur=self.p["size"]
        for name,key in core.RATIOS:
            w,h=core.SIZES[key]
            m.add_command(label=("✓  " if key==cur else "     ")+f"{name}      {w} × {h}",command=lambda k=key:self.pick_ratio(k))
        m.add_separator();m.add_command(label="     Độ phân giải và FPS khác…",command=self.canvas_settings)
        m.update_idletasks()
        try:m.tk_popup(button.winfo_rootx(),max(0,button.winfo_rooty()-m.winfo_reqheight()-2))      # mo len phia tren (nut nam sat day cua so)
        finally:m.grab_release()
    def pick_ratio(self,key):
        """Chon ti le khung hinh o menu duoi trinh phat. Doi do phan giai theo ti le (hinh keo / co gian giu nguyen ti le theo khung)."""
        if key not in core.SIZES or key==self.p["size"]:return
        self.res.set(key);self.set_canvas()
    @staticmethod
    def _set_xform(o,z,ox,oy):
        """Ghi thu phong / do lech hinh vao clip; gia tri mac dinh (vua khung, giua) thi bo khoa cho gon."""
        z=core.clamp(z,core.ZOOM_MIN,core.ZOOM_MAX)
        for k,v,tol in (("zoom",round(z,4),.001),("ox",round(core.clamp(ox,-1,1),4),.0005),("oy",round(core.clamp(oy,-1,1),4),.0005)):
            if abs(v-(1. if k=="zoom" else 0.))<tol:o.pop(k,None)
            else:o[k]=v
    def _xform_all_on(self):
        v=self.__dict__.get("xform_all")
        return bool(v.get()) if v is not None else False
    def _xform_targets(self,i,force_all=False):
        """Cac clip hang Video nhan CUNG thu phong / do lech voi clip i: cum quet chon (tu 2 clip, co clip i) uu tien; khong thi moi clip khi bat «Ap cho moi clip» (hoac force_all). Bo khoang trong va clip tren hang dang khoa."""
        n=len(self.p["clips"]);scope=self.__dict__.get("_xform_scope")
        if not scope and not force_all and self.__dict__.get("_multi") and self._multi_valid():scope=set(self._multi["ids"])
        if scope and i in scope:idx=sorted(scope)
        elif force_all or self._xform_all_on():idx=range(n)
        else:return [i]
        out=[k for k in idx if 0<=k<n and not self.p["clips"][k].get("gap") and not self._locked(("clips",k),say=False)]
        return out if i in out else [i]
    def _broadcast_xform(self,i,force_all=False):
        """Chep thu phong + do lech cua clip i sang cac clip cung nhom (xem _xform_targets). Tra ve so clip khac da doi."""
        src=self.p["clips"][i];z=core.clip_zoom(src);ox,oy=core.clip_shift(src);n=0
        for k in self._xform_targets(i,force_all):
            if k==i:continue
            c=self.p["clips"][k];before=(core.clip_zoom(c),core.clip_shift(c))
            self._set_xform(c,z,ox,oy)
            if (core.clip_zoom(c),core.clip_shift(c))!=before:n+=1
        self._xform_n=max(self.__dict__.get("_xform_n",0),n)
        return n
    def apply_xform_all(self):
        """Nut «Ap ngay»: dat thu phong + vi tri cua clip dang chon cho moi clip hang Video (hoac ca cum quet chon)."""
        if self._export_lock() or not self.sel or self.sel[0]!="clips":return
        o=self.current()
        if o is None or o.get("gap"):return
        dirty,redo=self.dirty,self.redo
        self.checkpoint()
        n=self._broadcast_xform(self.sel[1],force_all=True)
        self._xform_n=0
        if not n:
            if self.undo:self.undo.pop()
            self.dirty,self.redo=dirty,redo
            self.message.set("Mọi clip đã có cùng thu phóng và vị trí.");return
        self.refresh()
        self.message.set(f"Đã áp thu phóng {core.clip_zoom(o)*100:g}% và vị trí cho thêm {n} clip. Ctrl+Z để hoàn tác.")
    def _clip_aspect(self,c):
        """Ti le rong / cao that cua hinh (anh doc tieu de, video do bang ffmpeg mot lan roi nho)."""
        path=str(c.get("path",""));cache=self.__dict__.setdefault("_asp_cache",{});bad=self.__dict__.setdefault("_asp_bad",set())
        if path in cache:return cache[path]
        W,H=core.SIZES[self.p["size"]]
        if path in bad:return W/H                                       # da thu doc ma khong duoc: khong goi ffmpeg lai o moi lan ve
        try:
            if Path(path).suffix.lower() in core.PICTURE:
                with Image.open(path) as im:
                    sw,sh=im.size
                    if im.getexif().get(274,1) in (5,6,7,8):sw,sh=sh,sw
            else:sw,sh=core.probe(self.ff(),path)["size"] or (0,0)
            if sw>0 and sh>0:
                cache[path]=sw/sh;return cache[path]
        except Exception:pass
        bad.add(path);return W/H                                        # khong doc duoc: coi nhu vua ti le khung
    def _clip_at_playhead(self):
        if not self.p["clips"]:return None
        starts,_,_=self._clip_table();c=self.p["clips"][max(0,bisect.bisect_right(starts,self.t)-1)]
        return None if c.get("gap") else c
    def _xform_geo(self,x,y,w,h):
        """Hop hinh cua clip hang Video dang chon khi vach phat nam trong clip do (toa do tren canvas khung xem): dung de ve khung chon + nut goc va bat keo / co gian."""
        if not self.sel or self.sel[0]!="clips" or core.lane_flag(self.p,0,"hide") or not self.p["clips"]:return None
        starts,_,_=self._clip_table();i=max(0,bisect.bisect_right(starts,self.t)-1)
        if i!=self.sel[1]:return None
        c=self.p["clips"][i]
        if c.get("gap"):return None
        asp=None
        fr=self.frame
        if fr is not None and fr.height>0:
            fa=edit_adjust.turn_aspect(fr.width/fr.height,c)                      # clip xoay 90 / 270: rong <-> cao
            if abs(fa-w/h)>.005*w/h:asp=fa          # khung da vua hinh (khong vien den): ti le dung theo hinh
        if asp is None:asp=edit_adjust.turn_aspect(self._clip_aspect(c),c)
        fw,fh=(float(w),w/asp) if asp>w/h else (h*asp,float(h))
        x0,y0,x1,y1=core.xform_rect(w,h,fw,fh,c)
        return dict(i=i,box=(x+x0,y+y0,x+x1,y+y1),cx=x+(x0+x1)/2,cy=y+(y0+y1)/2,pw=x1-x0,ph=y1-y0,fw=fw,fh=fh)
    def fit_clip(self,mode):
        """«Vừa khung» (thu phong 100 %, giua) hoac «Lấp đầy khung» (phong vua du de khong con vien den)."""
        if self._export_lock() or not self.sel or self.sel[0]!="clips":return
        old=self.current()
        if old is None or old.get("gap"):return
        new={}
        for k in self._xform_targets(self.sel[1]):                 # moi clip tinh theo ti le hinh rieng cua no
            c=self.p["clips"][k];o=copy.copy(c);z=1.
            if mode=="fill":
                W,H=core.SIZES[self.p["size"]];asp=edit_adjust.turn_aspect(self._clip_aspect(o),o);fa=W/H;z=max(asp/fa,fa/asp)
            self._set_xform(o,z,0.,0.)
            if o!=c:new[k]=o
        if new:
            self.checkpoint()
            for k,o in new.items():self.p["clips"][k]=o
            self.refresh()
            if len(new)>1:self.message.set(f"Đã áp «{'Lấp đầy khung' if mode=='fill' else 'Vừa khung'}» cho {len(new)} clip. Ctrl+Z để hoàn tác.")
    def ask_name(self,title,prompt):
        return edit_ask.ask_text(self,title,prompt)
    def color_dialog(self,tab="hsl"):
        """Hop HSL / duong cong cho clip hang Video dang chon."""
        if self._export_lock() or not self.sel or self.sel[0]!="clips" or self._locked(self.sel):return None
        o=self.current()
        if o is None or o.get("gap"):return None
        return edit_color_ui.ColorDialog(self,tab)
    def reset_adjust(self):
        """Dua mau, bo loc, mo dan va xoay cua clip dang chon ve mac dinh (xoa het khoa)."""
        if self._export_lock() or not self.sel or self.sel[0]!="clips":return
        old=self.current()
        if old is None or old.get("gap"):return
        o=copy.copy(old);edit_adjust.reset(o)
        if o!=old:
            self.checkpoint();self.p["clips"][self.sel[1]]=o;self.refresh()
        self._multi_force(edit_adjust.KEYS)
    def _sync_xform_fields(self,c):
        ox,oy=core.clip_shift(c)
        self.fields["zoom"].set(f"{core.clip_zoom(c)*100:g}")
        self.fields["ox"].set(f"{ox*100:.1f}".rstrip("0").rstrip("."));self.fields["oy"].set(f"{oy*100:.1f}".rstrip("0").rstrip("."))
    def _start_vclip_drag(self,e,geo,grip):
        c=self.p["clips"][geo["i"]]
        self.drag=("vclip",e.x,e.y,dict(orig=copy.copy(c),geo=geo,i=geo["i"],dirty=self.dirty,redo=self.redo),grip or None,None)
        self.drag_recorded=False;self._link=None
    def _vclip_drag(self,e):
        """Keo trong hop hinh: goc = co gian quanh tam (nhay vua phai: 60 % khoang keo, giu Shift = chinh min 18 %), ben trong = di chuyen (hut vao giua khung)."""
        _,x0,y0,st,grip,_=self.drag
        if self._export_lock(say=False):self.drag=None;return
        g=st["geo"];c=self.p["clips"][st["i"]];orig=st["orig"];_,_,w,h=self.geom()
        if not self.__dict__.get("drag_recorded",False) and max(abs(e.x-x0),abs(e.y-y0))<3:return           # run tay: chua tinh la keo
        self.drag_checkpoint(orig)
        fine=bool(getattr(e,"state",0)&1)                                                       # Shift
        z0=core.clip_zoom(orig);ox,oy=core.clip_shift(orig);z=z0;guides=(False,False)
        if grip:
            d0=math.hypot(x0-g["cx"],y0-g["cy"]);d1=math.hypot(e.x-g["cx"],e.y-g["cy"])
            z=z0*max(.2,1+(.18 if fine else .6)*(d1-d0)/max(d0,80.))
            z=core.clamp(z,core.ZOOM_MIN,core.ZOOM_MAX)
            if not fine and abs(z-1)<.04:z=1.                                                   # hut ve «vua khung»
        else:
            k=.25 if fine else 1.
            ox+=k*(e.x-x0)/w;oy+=k*(e.y-y0)/h
        pw,ph=g["fw"]*z,g["fh"]*z                                                              # hinh luon con it nhat 25 % (toi thieu 24 px) nam trong khung de con duong keo lai
        lx=((w+pw)/2-min(pw*.25,max(24,w*.1)))/w;ly=((h+ph)/2-min(ph*.25,max(24,h*.1)))/h
        ox=core.clamp(ox,-lx,lx);oy=core.clamp(oy,-ly,ly)
        if not grip and not fine:
            nx,ny,guides=TLm.centre_snap(.5+ox,.5+oy,w,h);ox,oy=nx-.5,ny-.5
        self._set_xform(c,z,ox,oy);self._guides=guides
        self._broadcast_xform(st["i"])
        self._sync_xform_fields(c);self.draw()
    def apply_voice_all(self):
        if self.rendering or self.aligning or not self.sel or self.sel[0]!="audio":return
        if not self.apply():return
        import edit_align
        cur=self.p["audio"][self.sel[1]]
        self.checkpoint()
        n=edit_align.apply_voice_all(self.p,cur.get("voice_fx","Không"),cur.get("semitones",0.),cur.get("gain",1.),extra=(self.sel[1],),pitch=cur.get("pitch",False))
        self.refresh()
        self.message.set(f"Đã áp cho {n} đoạn giọng: bộ lọc «{cur.get('voice_fx','Không')}», cao độ {cur.get('semitones',0):+g} nửa cung, đổi cao độ theo tốc độ {'bật' if cur.get('pitch') else 'tắt'}, âm lượng {cur.get('gain',1):g}×. Tốc độ từng đoạn giữ nguyên; thời gian lệch thì bấm 🎯 Tự căn audio.")
    def listen_voice(self):
        if self.voice_listening or self.rendering or not self.sel or self.sel[0]!="audio":
            return
        try:
            ff=self.ff()
        except Exception as e:
            return self.err(e)
        if not self.apply():
            return
        clip=dict(self.current())
        at=self.t
        preset=clip.get("voice_fx","Không")
        self.on_hide()
        self.voice_listening=True
        self.voice_listen.configure(state="disabled")
        self.message.set("Đang nghe thử: "+preset+" (tối đa 6 giây)")
        def work():
            import shutil,subprocess,sys,tempfile
            error=None
            try:
                with tempfile.TemporaryDirectory(prefix="autostudio-voice-") as d:
                    path=Path(d)/"preview.wav"
                    core.voice_sample(ff,clip,path,at)
                    if sys.platform=="win32":
                        import winsound
                        winsound.PlaySound(str(path),winsound.SND_FILENAME|winsound.SND_NODEFAULT)
                    elif sys.platform=="darwin":
                        subprocess.run(["afplay",str(path)],check=True,timeout=15)
                    else:
                        player=shutil.which("ffplay")
                        if not player:raise RuntimeError("Chưa có trình phát ffplay để nghe thử.")
                        subprocess.run([player,"-nodisp","-autoexit","-loglevel","error",str(path)],check=True,timeout=15)
            except Exception as e:error=e
            self.q.put(("voice_listened",(preset,error)))
        threading.Thread(target=work,daemon=True).start()

    def custom_font(self):
        if self._export_lock():return
        if not self.sel or self.sel[0]!="layers" or self.current()["kind"]!="text":return self.err("Chọn lớp chữ trước.")
        p=self.ask_paths("Chọn font có quyền sử dụng",{".ttf",".otf"})
        if not p:return
        try:
            from PIL import ImageFont
            family=ImageFont.truetype(p,24).getname()[0]
            self.checkpoint();self.current().update(font=family,font_file=p);self.refresh()
        except Exception as e:self.err(e)
    def style_all(self):
        if self._export_lock():return
        if self.sel and self.sel[0]=="layers" and self.current()["kind"]=="text" and self.apply():
            self.checkpoint();o=self.current()
            for x in self.p["layers"]:
                if x["kind"]=="text":
                    x.update({k:o[k] for k in ("x","y","size","font","look")})
                    if o.get("font_file"):x["font_file"]=o["font_file"]
                    else:x.pop("font_file",None)
            self.refresh()
    def cut_layer(self,mode):
        """S / Q / W (và 3 nút trên thanh timeline) khi đang chọn một lớp không phải đoạn video: tách / cắt đầu / cắt đuôi tại vạch phát."""
        if self._export_lock():return "break"
        group,i=self.sel
        if self._locked(self.sel):return "break"
        o=self.p[group][i]
        if not TLm.can_cut(o,self.t):
            self.message.set("Đưa vạch phát vào giữa lớp đang chọn (cách hai đầu ít nhất 0,1 giây) rồi mới cắt.");return "break"
        self.checkpoint()
        if mode=="split":
            right=TLm.split_at(o,self.t);self.p[group].insert(i+1,right);self.sel=(group,i+1)
            self.message.set("Đã tách lớp làm hai tại vạch.")
        else:
            TLm.trim_to(o,self.t,mode)
            self.message.set("Đã cắt bỏ phần đầu lớp đến vạch." if mode=="head" else "Đã cắt bỏ phần cuối lớp từ vạch.")
        self.refresh();self.timeline.focus_set()
        return "break"
    def cut_at_playhead(self,mode):
        if self._export_lock():return "break"
        self.on_hide()
        if self.sel and self.sel[0]!="clips":return self.cut_layer(mode)
        if TLm.lane_state(self.p,0).get("lock"):
            self.message.set("Hàng «Video» đang khóa — bấm biểu tượng khóa ở đầu hàng để mở.");return "break"
        if self.sel and self.sel[0]=="clips" and not (self.__dict__.get("_multi") and self._multi_valid()):
            index=self.sel[1]
        else:
            index=-1
            start=0.
            for i,c in enumerate(self.p["clips"]):
                if start<=self.t<start+core.amount(c):
                    index=-1 if c.get("gap") else i
                    break
                start+=core.amount(c)
        try:
            old=self.p["clips"]
            clips,selected,self_t=core.cut_clip(old,index,self.t,mode,self.p["fps"])
            linked={}
            if mode in ("head","tail"):
                a=sum(core.amount(c) for c in old[:index])
                before,after=core.amount(old[index]),core.amount(clips[index])
                if not getattr(self,"snap_main",True):
                    clips.insert(index if mode=="head" else index+1,TLm.gap_clip(before-after))
                    clips=TLm.compact_gaps(clips)
                    self_t=a+(before-after if mode=="head" else after)
                    pos=0.
                    for j,c in enumerate(clips):
                        if abs(pos-(self_t if mode=="head" else a))<.001 and not c.get("gap"):
                            selected=j;break
                        pos+=core.amount(c)
                elif getattr(self,"snap_link",False):
                    span=(a,a+before-after) if mode=="head" else (a+after,a+before)
                    linked=TLm.Ripple([span]).tracks(self.p)
        except ValueError as exc:
            self.message.set(str(exc))
            return "break"
        self.checkpoint();self.p["clips"]=clips;self.sel=("clips",selected);self.t=self_t
        self.p.update(linked)
        self._group_selection=frozenset();self._multi=None
        self.refresh()
        if linked:
            self.message.set("Đã cắt và hút các hàng liên kết về sát chỗ cắt.")
        elif mode=="split":
            self.message.set("Đã tách clip tại vạch phát.")
        else:
            self.message.set("Đã cắt video. Mốc của giọng, ảnh và phụ đề vẫn giữ nguyên.")
        self.timeline.focus_set()
        return "break"
    def _clip_index_at(self,t):
        start=0.
        for i,c in enumerate(self.p["clips"]):
            d=core.amount(c)
            if start<=t<start+d:return -1 if c.get("gap") else i
            start+=d
        return len(self.p["clips"])-1 if self.p["clips"] and t>=start-.001 else -1
    def flip_clip(self,event=None):
        """Lat ngang (soi guong) clip tren hang Video: clip dang chon, khong chon thi clip o vach phat. Bam lan nua de tra lai. Ap dung ca luc xem lan luc xuat."""
        if self._export_lock():return "break"
        self.on_hide()
        group=getattr(self,"_group_selection",frozenset())
        if len(group)>1:
            if TLm.lane_state(self.p,0).get("lock"):
                self.message.set("Hàng «Video» đang khóa. Mở khóa trước khi lật.");return "break"
            q=self.p["clips"]
            picked=[q[i] for kind,i in sorted(group) if kind=="clips" and 0<=i<len(q) and not q[i].get("gap")]
            if not picked:
                self.message.set("Cụm đang chọn không có đoạn nào trên hàng Video.");return "break"
            self.checkpoint()
            turn_on=_toggle_horizontal(picked)
            self._group_selection=group
            if self.__dict__.get("_multi") and self._multi_valid():self._multi["base"]=edit_attrs.multi_snapshot(q[self._multi["primary"]])
            self._fcache={};self.frame_key=None
            self.refresh();self.timeline.focus_set()
            self.message.set(("Đã lật ngang" if turn_on else "Đã bỏ lật ngang")+f" {len(picked)} đoạn đã chọn.")
            return "break"
        if self.sel and self.sel[0]!="clips":
            self.message.set("Nút lật áp dụng cho clip trên hàng «Video»: bấm chọn một clip ở hàng Video (hoặc đặt vạch phát lên clip) rồi lật.");return "break"
        if TLm.lane_state(self.p,0).get("lock"):
            self.message.set("Hàng «Video» đang khóa — bấm biểu tượng khóa ở đầu hàng để mở.");return "break"
        index=self.sel[1] if self.sel and self.sel[0]=="clips" else self._clip_index_at(self.t)
        if not self.p["clips"] or index<0:
            self.message.set("Thêm video vào hàng Video trước khi lật.");return "break"
        self.checkpoint()
        c=self.p["clips"][index]
        on="h" not in str(c.get("flip") or "")
        if on:c["flip"]="h"
        else:c.pop("flip",None)
        self.sel=("clips",index);self._fcache={};self.frame_key=None
        self.refresh()
        self.message.set("Đã lật ngang clip (soi gương). Bấm F hoặc nút lật lần nữa để trả lại." if on else "Đã bỏ lật clip.")
        return "break"
    def flip_all_video(self):
        """Lật ngang toàn bộ hàng Video, không lật chữ, logo, vùng che hay đổi mốc."""
        if self._export_lock():return "break"
        if TLm.lane_state(self.p,0).get("lock"):
            self.message.set("Hàng «Video» đang khóa. Mở khóa để lật cả video.")
            return "break"
        clips=[c for c in self.p["clips"] if not c.get("gap")]
        if not clips:
            self.message.set("Chưa có clip trên hàng Video để lật.")
            return "break"
        self.on_hide()
        self.checkpoint()
        turn_on=_toggle_horizontal(clips)
        self._fcache={};self.frame_key=None
        self.refresh();self.timeline.focus_set()
        self.message.set(("Đã lật ngang" if turn_on else "Đã bỏ lật ngang")+
                         f" {len(clips)} đoạn trên hàng Video. Ctrl+Z để hoàn tác.")
        return "break"

    def remove(self):
        if self._export_lock():return
        selected=self._group_selection or ({self.sel} if self.sel else ())
        if not selected:
            self.message.set("Chọn lớp hoặc kéo khung trên timeline để chọn nhiều đoạn.");return
        keys=[(lane,i) for lane,i in selected if lane in ("clips","audio","layers")
              and 0<=i<len(self.p[lane]) and not self._locked((lane,i),say=False)]
        if not keys:
            if self.sel:self._locked(self.sel)
            return
        clip_ids={i for lane,i in keys if lane=="clips"}
        keep_gap=bool(clip_ids and not getattr(self,"snap_main",True))
        ripple=TLm.Ripple(TLm.video_delete_spans(self.p["clips"],clip_ids)) if clip_ids and not keep_gap and getattr(self,"snap_link",False) else None
        try:
            linked=ripple.tracks(self.p,keys) if ripple else {}
        except ValueError as exc:
            self.message.set(str(exc));return
        self.checkpoint()
        for lane,i in sorted(keys,reverse=True):
            if lane in linked:continue
            if lane=="clips" and keep_gap:
                self.p[lane][i]=TLm.gap_clip(core.amount(self.p[lane][i]))
            else:self.p[lane].pop(i)
        if keep_gap:self.p["clips"]=TLm.compact_gaps(self.p["clips"])
        self.p.update(linked)
        if ripple:self.t=ripple.at(self.t)
        self.sel=None;self._group_selection=frozenset();self.refresh()
        if linked:self.message.set("Đã xóa và hút video, giọng, phụ đề, lớp phủ về sát chỗ cắt. Ctrl+Z để hoàn tác.")
        elif keep_gap:self.message.set("Đã xóa, giữ khoảng trống vì Hút đoạn chính đang tắt. Ctrl+Z để hoàn tác.")
        elif clip_ids:self.message.set("Đã xóa. Hàng Video khép sát; các hàng khác giữ nguyên mốc vì Liên kết tắt. Ctrl+Z để hoàn tác.")
        elif len(keys)>1:self.message.set(f"Đã xóa {len(keys)} đoạn/lớp. Ctrl+Z lấy lại cả cụm.")

    def _locked(self,sel,say=True):
        """Lớp / đoạn `sel` nằm trên hàng đang khóa (🔒 đầu hàng) thì không cho sửa; nói rõ lý do."""
        try:o=self.p[sel[0]][sel[1]]
        except (KeyError,IndexError,TypeError):return False
        if not TLm.is_locked(self.p,sel[0],o):return False
        if say:self.message.set(f"Hàng «{TLm.LANE_NAMES[TLm.lane_of(sel[0],o)]}» đang khóa — bấm biểu tượng khóa ở đầu hàng để mở.")
        return True
    def reorder(self,offset):
        if self._export_lock():return
        if self.sel and self.sel[0]=="clips" and not self._locked(self.sel):
            n=self.sel[1];i=n+offset;q=self.p["clips"]
            if 0<=i<len(q):
                self.checkpoint();q[n],q[i]=q[i],q[n];self.sel=("clips",i);self.refresh()
    def refresh(self,inspect=True):
        self._multi_sync()
        if self.suggestions and self.suggest_source!=self._source_key():
            self.drop_suggestions(reset_message=False)
        self._ctab=None
        d=max(.1,core.length(self.p),max((o["end"] for o in self.p["layers"]),default=0))
        self.t=min(self.t,d);self.seek.configure(to=d);self.scale.set(self.t)
        if inspect:self.inspect()
        self._sync_ratio()
        self.draw_media();self.draw();self.draw_timeline();self._sync_zoom()
        self._autosave_soon()
    def _autosave_soon(self):
        """Sua xong (xoa phu de / clip...) thi tu luu sau 0,4 giay, khong doi chu ky 8 giay: thoat ngay sau khi xoa, mo lai khong bi hien lai."""
        self._multi_sync()
        if not self.__dict__.get("_auto_ready"):return
        job=self.__dict__.get("_autosave_job")
        try:
            if job:self.after_cancel(job)
            self._autosave_job=self.after(400,self._autosave_fire)
        except (tk.TclError,AttributeError):pass
    def _autosave_fire(self):
        self._autosave_job=None
        try:self.autosave_now()
        except Exception:pass
    # ---- nhieu du an (tab du an tren cung): ＋ Dự án mới, ✕ xoa ----
    def _project_write(self,doc=None):
        prj=self.__dict__.get("projects")
        if prj is None or not prj.cur:return False
        try:
            d=doc if doc is not None else self._doc()
            d=dict(d);d.pop("src",None)
            ok=prj.write(prj.cur,d)
            if ok:
                try:self.saved_lb.configure(text="✓ Đã tự lưu "+time.strftime("%H:%M:%S"))
                except (tk.TclError,AttributeError):pass
            return ok
        except Exception:return False
    def _project_busy(self):
        if self.rendering or self.aligning or self.scan_token is not None:
            self.message.set("Đang xuất / căn / tạo phụ đề / tự dựng — chờ xong rồi đổi dự án.");return True
        return False
    def _project_load(self,d):
        """Nap tep du an (thay ca bo dong thoi gian), khong ghi de du an khac."""
        d=d if isinstance(d,dict) else None
        blank={"clips":[],"audio":[],"layers":[],"size":self.p.get("size") if self.p.get("size") in core.SIZES else next(iter(core.SIZES)),"fps":self.p.get("fps",30),"source_gain":.25,"version":1}
        try:
            if d is not None:self._check_doc(dict(d,version=1))
        except ValueError:d=None
        self.tl_tabs=None
        self._adopt(dict(d or blank,version=1),None,dirty=False)
        self._auto_sig=None
    def project_new(self):
        if self._project_busy():return
        self.autosave_now();self._project_write()
        prj=self.projects;prj.ensure()
        prj.add(after=prj.cur)
        self._reset_controls()
        self._project_load(None);self._project_write();self.proj_bar.draw()
        self.message.set("Đã tạo «%s». Bấm tab dự án để quay lại dự án cũ."%prj.name_of(prj.cur))
    def _reset_controls(self):
        """Du an moi: moi thanh keo / lua chon / cong tac ve mac dinh nhu chua chinh gi (khung hinh, FPS, giong doc, kieu chon...)."""
        self.p["size"]=next(iter(core.SIZES));self.p["fps"]=30
        for var,v in ((self.res,self.p["size"]),(self.fps,"30")):
            try:var.set(v)
            except tk.TclError:pass
        for name,v in (("tts_fx","Không"),("tts_pitch","0"),("tts_gain","1"),("tts_speed","1"),("tts_eff","Không"),("tts_voice",TTS_AUTO)):
            var=self.__dict__.get(name)
            if var is not None:var.set(v)
        for name,v in (("tts_pitch_on",False),("pitch",False),("xform_all",True),("clip_dn",False),("clip_ln",False),("clip_stab",False)):
            var=self.__dict__.get(name)
            if var is not None:var.set(v)
        if self.__dict__.get("ck_var") is not None:self.ck_var.set("Không");self.ck_sim.set(.14)
        self._text_tab="edit";self.snap_auto=self.snap_main=self.snap_link=True
        try:self._paint_snap()
        except Exception:pass
        self.sel=None;self._group_selection=frozenset()
    def project_open(self,pid):
        prj=self.projects
        if pid==prj.cur or self._project_busy():return
        self.autosave_now();self._project_write()
        prj.cur=pid;prj.save()
        self._project_load(prj.read(pid));self.autosave_now();self.proj_bar.draw()
        self.message.set("Đang mở «%s»."%prj.name_of(pid))
    def project_rename(self,pid):
        from tkinter import simpledialog
        name=simpledialog.askstring("Đổi tên dự án","Tên mới:",initialvalue=self.projects.name_of(pid),parent=self)
        if name and name.strip():self.projects.rename(pid,name);self.proj_bar.draw()
    def project_delete(self,pid):
        prj=self.projects
        if self._project_busy():return
        name=prj.name_of(pid)
        if not messagebox.askyesno("Xóa dự án","Xóa dự án «%s»?\n\nDự án được chuyển vào thư mục edit_backups (lấy lại được). Video, giọng và ảnh gốc trên ổ đĩa KHÔNG bị xóa."%name,parent=self):return
        was=pid==prj.cur
        nxt=prj.remove(pid)
        if was:
            if nxt is None:
                prj.add();self._project_load(None)
            else:self._project_load(prj.read(nxt))
            self.autosave_now();self._project_write()
        self.proj_bar.draw()
        self.message.set("Đã xóa dự án «%s» (tệp nằm trong edit_backups)."%name)
    # ---- nhieu dong thoi gian (Multi-Timeline) ----
    def _tl_draw(self):
        try:
            tabs=self.__dict__.get("tl_tabs") or ()
            if tabs and self.__dict__.get("tl_title") is not None:self.tl_title.configure(text=tabs[min(self.tl_i,len(tabs)-1)]["name"])
        except (tk.TclError,AttributeError):pass
        st=self.__dict__.get("tl_strip")
        if st is not None:
            try:st.draw()
            except (tk.TclError,AttributeError):pass
    def _tl_store_current(self):
        t=self.tl_tabs[self.tl_i]
        t.update(p=None,undo=self.undo,redo=self.redo,t=self.t,tzoom=self.tzoom,tleft=self.tleft)
        return t
    def _tl_busy(self):
        if self.rendering or self.aligning or self.scan_token is not None:
            self.message.set("Đang xuất / căn / tạo phụ đề / tự dựng — chờ xong rồi đổi dòng thời gian.");return True
        if self.suggestions:
            self.message.set("Áp dụng hoặc bỏ đề xuất vùng mờ trước khi đổi dòng thời gian.");return True
        return False
    def tl_switch(self,i):
        """Chuyen tab: cat ban dung / vach phat / phong / Hoan tac cua tab dang mo, nap cua tab moi. Tab an chi la du lieu (khong giu khung hinh, luong phat)."""
        if not (0<=i<len(self.tl_tabs)) or i==self.tl_i:return
        if self._tl_busy():return
        self.on_hide()
        cur=self.tl_tabs[self.tl_i];live=self.p
        self._tl_store_current();cur["p"]=live
        nxt=self.tl_tabs[i]
        self.p=nxt["p"] or edit_tabs.blank_project(dict(live,size=live.get("size")));nxt["p"]=None
        self.undo=nxt.get("undo") or [];self.redo=nxt.get("redo") or []
        self.t=float(nxt.get("t",0.));self.tzoom=float(nxt.get("tzoom",1.));self.tleft=float(nxt.get("tleft",0.))
        self.tl_i=i;self.sel=None;self._group_selection=frozenset();self.frame=None;self.frame_key=None;self._ctab=None
        if self.p.get("size") not in core.SIZES:self.p["size"]=next(iter(core.SIZES))
        self.res.set(self.p["size"]);self.fps.set(str(self.p.get("fps",30)))
        self._stop_streams();self.refresh();self._tl_draw()
        self.message.set("Đang ở «%s»."%nxt["name"])
    def tl_new(self,dup=False):
        if self._tl_busy():return
        live=self.p
        base=edit_tabs.unique_name(self.tl_tabs)
        p=edit_tabs.clone_project(live) if dup else edit_tabs.blank_project(live)
        self.tl_tabs.append(edit_tabs.new_tab(base,p))
        self._tl_draw();self.tl_switch(len(self.tl_tabs)-1)
    def tl_duplicate(self,i):
        if self._tl_busy() or not (0<=i<len(self.tl_tabs)):return
        src=self.p if i==self.tl_i else self.tl_tabs[i]["p"]
        name=self.tl_tabs[i]["name"]+" (bản sao)"
        self.tl_tabs.insert(i+1,edit_tabs.new_tab(name,edit_tabs.clone_project(src)))
        if i<self.tl_i:self.tl_i+=1
        self._tl_draw();self.tl_switch(i+1)
    def tl_rename(self,i):
        if not (0<=i<len(self.tl_tabs)):return
        from tkinter import simpledialog
        name=simpledialog.askstring("Đổi tên dòng thời gian","Tên mới:",initialvalue=self.tl_tabs[i]["name"],parent=self)
        if name and name.strip():
            self.tl_tabs[i]["name"]=name.strip()[:60];self._tl_draw();self._autosave_soon()
    def tl_pin(self,i):
        if 0<=i<len(self.tl_tabs):
            t=self.tl_tabs[i];t["pinned"]=not t["pinned"];self._tl_draw();self._autosave_soon()
            self.message.set(("Đã ghim «%s» (không bị đóng nhanh)." if t["pinned"] else "Đã bỏ ghim «%s».")%t["name"])
    def tl_close(self,i):
        if not (0<=i<len(self.tl_tabs)):return
        t=self.tl_tabs[i]
        if t["pinned"]:return self.message.set("«%s» đang ghim: bỏ ghim rồi mới đóng."%t["name"])
        if len(self.tl_tabs)<=1:return self.message.set("Cần giữ ít nhất một dòng thời gian.")
        if i==self.tl_i and self._tl_busy():return
        content=edit_tabs.has_content(self.p if i==self.tl_i else t["p"])
        if content and not messagebox.askyesno("Đóng dòng thời gian","Đóng «%s»? Các clip và lớp trên dòng thời gian này sẽ bị bỏ (video gốc trên ổ đĩa không bị xóa)."%t["name"],parent=self):return
        if i==self.tl_i:
            nxt=i-1 if i>0 else 1
            self.tl_switch(nxt)
            if self.tl_i==i:return
        res=edit_tabs.close_one(self.tl_tabs,i,self.tl_i)
        if res:
            self.tl_tabs,self.tl_i=res;self._tl_draw();self._autosave_soon()
            self.message.set("Đã đóng «%s»."%t["name"])
    def tl_close_unpinned(self):
        n=sum(1 for k,t in enumerate(self.tl_tabs) if not t["pinned"] and k!=self.tl_i)
        if not n:return self.message.set("Không có dòng thời gian chưa ghim nào để đóng.")
        if not messagebox.askyesno("Đóng nhanh","Đóng %d dòng thời gian chưa ghim (giữ tab đang mở và các tab đã ghim)?"%n,parent=self):return
        self.tl_tabs,self.tl_i,n=edit_tabs.close_unpinned(self.tl_tabs,self.tl_i)
        self._tl_draw();self._autosave_soon();self.message.set("Đã đóng %d dòng thời gian chưa ghim."%n)
    def tl_move(self,a,b):
        self.tl_tabs,self.tl_i=edit_tabs.move(self.tl_tabs,a,b,self.tl_i);self._tl_draw();self._autosave_soon()
    def toggle_top(self):
        """Anh / video chong: dua len tren phu de (hoac xuong duoi) — khung xem va ban xuat cung thu tu."""
        if not self.sel or self.sel[0]!="layers" or self._export_lock():return
        o=self.current()
        if o.get("kind") not in ("image","video"):return
        self.checkpoint()
        if o.get("top"):o.pop("top",None)
        else:o["top"]=True
        self.refresh()
        self.message.set("Lớp đang nằm "+("TRÊN phụ đề." if o.get("top") else "dưới phụ đề."))
    def _t_window(self):
        """(tong do dai thuoc, rong cua so nhin) tinh bang giay. Tong = ban dung + cho trong sau diem cuoi (nhu CapCut: keo lop ra khoang trong thoai mai)."""
        d=TLm.window_total(float(self.seek.cget("to")))
        span=max(min(MIN_SPAN,d),d/max(MIN_TL_ZOOM,self.tzoom))
        self.tleft=core.clamp(self.tleft,0,max(0,d-span))
        return d,span
    def _zmax(self):
        return max(1.,TLm.window_total(float(self.seek.cget("to")))/MIN_SPAN)
    def _sync_zoom(self):
        if getattr(self,"zoomvar",None) is None:return
        zm=self._zmax();v=math.log(max(MIN_TL_ZOOM,self.tzoom)/MIN_TL_ZOOM)/math.log(zm/MIN_TL_ZOOM)
        self._zoom_busy=True
        try:self.zoomvar.set(min(1.,max(0.,v)))
        finally:self._zoom_busy=False
    def _tl_soon(self):
        """Gom nhieu lan ve timeline (keo thanh phong) thanh 1 lan moi ~16 ms cho muot."""
        if getattr(self,"_tl_job",None):return
        def run():
            self._tl_job=None;self.draw_timeline()
        self._tl_job=self.after(16,run)
    def _zoom_slider(self,value):
        if getattr(self,"_zoom_busy",False):return
        d,_=self._t_window();target=MIN_TL_ZOOM*(self._zmax()/MIN_TL_ZOOM)**float(value)
        self.tzoom,self.tleft,_=timeline_window(d,self.tleft,self.tzoom,self.t,target/max(MIN_TL_ZOOM,self.tzoom))
        self._tl_soon()
    def zoom_timeline(self,factor,anchor=None):
        d,_=self._t_window()
        self.tzoom,self.tleft,_=timeline_window(d,self.tleft,self.tzoom,self.t if anchor is None else anchor,factor)
        self._sync_zoom();self.draw_timeline();self.timeline.focus_set()
        return "break"
    def _wheel_zoom(self,e,direction=None):
        d=direction if direction is not None else (1 if getattr(e,"delta",0)>0 else -1)
        at=self.tleft+(e.x-TL_X)/max(.01,self.tscale)
        return self.zoom_timeline(WHEEL_STEP**d,anchor=core.clamp(at,0,float(self.seek.cget("to"))))
    def zoom_span(self,seconds):
        """Phong tu dong de thay khoang `seconds` giay quanh vach phat."""
        d,_=self._t_window();self.tzoom=core.clamp(d/max(MIN_SPAN,seconds),MIN_TL_ZOOM,self._zmax())
        span=max(min(MIN_SPAN,d),d/self.tzoom);self.tleft=core.clamp(self.t-span/2,0,max(0,d-span))
        self._sync_zoom();self.draw_timeline();self.timeline.focus_set()
    def _typing_in_field(self,w):
        """Dang go chu trong mot o nhap CUA TRANG NAY (luc do Z / X... la chu, khong phai phim tat). Khong tinh: o nhap cua trang khac da bi an (con giu tieu diem tu truoc), o chon san (readonly)."""
        try:
            cls=w.winfo_class() if w is not None else ""
            if cls not in ("Entry","TEntry","Text","TCombobox","Spinbox","TSpinbox"):return False
            if cls=="TCombobox" and str(w.cget("state"))=="readonly":return False
            return bool(w.winfo_viewable())
        except (tk.TclError,KeyError,AttributeError):return False
    def _global_key(self,e):
        """Moi phim tat trang Edit di qua day: su kien -> to hop ("Ctrl+Shift+Z") -> viec trong bang phim (edit_keys, gan lai duoc).
        Viec pham vi "canvas" (phim cach, S / Q / W, Delete, Ctrl+Z, Ctrl+C...) chi chay khi dang bam trong khung xem / timeline nhu truoc."""
        try:
            if not self.winfo_viewable():return
            w=self.focus_get()
            if w is not None and w.winfo_toplevel() not in (self.winfo_toplevel(),self.__dict__.get("own_win")):return          # dang o hop thoai khac
        except (tk.TclError,KeyError):return                                                      # (KeyError: danh sach tha xuong cua o chon dang mo)
        if self._typing_in_field(w):return
        if (self.__dict__.get("pen") is True) and getattr(e,"keysym","")=="Escape":self.stop_pen();return
        if self.__dict__.get("_track_pick") is not None and getattr(e,"keysym","")=="Escape":self.stop_track_pick("Đã thôi chọn vật.");return
        keysym=getattr(e,"keysym","");char=getattr(e,"char","")
        try:state=int(getattr(e,"state",0) or 0)
        except (TypeError,ValueError):state=0
        kc=getattr(e,"keycode",None)
        kc=kc if isinstance(kc,int) and not isinstance(kc,bool) else None
        km=self.__dict__.get("keys") or edit_keys.KeyMap()
        act=km.lookup(edit_keys.combo_of(keysym,char,state,kc,os.name=="nt"))
        if act is None and not km.customized:                 # bo go tieng Viet doi keysym (chi con ma phim ao): duong cu cho Z / X / N / P...
            legacy=TLm.key_action(keysym,char,state,os.name=="nt",kc)
            act={"step_left_big":"step_left_1","step_right_big":"step_right_1"}.get(legacy,legacy)
        if act is None:return
        if edit_keys.SCOPE.get(act)=="canvas" and w not in (self.__dict__.get("preview"),self.__dict__.get("timeline")):return
        if act.startswith("step_"):
            try:
                if w is not None and w.winfo_class() in ARROW_OWN:return              # thanh keo / o chon / danh sach tu dung phim mui ten
            except (tk.TclError,KeyError):return
        try:
            if w is not None and w.winfo_class() in ("Entry","TEntry","Text","Spinbox","TSpinbox") and not w.winfo_viewable():self.timeline.focus_set()
        except (tk.TclError,KeyError):pass
        self.run_key_action(act,e)
        return "break"
    def run_key_action(self,act,e=None):
        if act in ("step_left","step_right","step_left_1","step_right_1"):self.step_playhead(-1 if "left" in act else 1,act.endswith("_1"))
        elif act=="to_start":self.goto_start()
        elif act=="zoom_in":self.zoom_timeline(ZOOM_STEP)
        elif act=="zoom_out":self.zoom_timeline(1/ZOOM_STEP)
        elif act=="snap_auto":self.toggle_snap("auto")
        elif act=="snap_main":self.toggle_snap("main")
        elif act=="link":self.toggle_snap("link")
        elif act=="play":self.toggle_play()
        elif act=="split":self.cut_at_playhead("split")
        elif act in ("tool_select","tool_blade"):self.set_tool(act[5:])
        elif act=="mark":self.toggle_mark()
        elif act=="cut_head":self.cut_at_playhead("head")
        elif act=="cut_tail":self.cut_at_playhead("tail")
        elif act=="flip":self.flip_clip()
        elif act=="delete":self.delete_key()
        elif act=="undo":self.undo_key()
        elif act=="redo":self.redo_key()
        elif act=="copy":self.copy_main_clips()
        elif act=="paste":self.paste_main_clips()
        elif act=="copy_attrs":self.copy_attrs()
        elif act=="paste_attrs":self.paste_attrs()
        elif act=="add_text":self.add_text()
        elif act=="tl_new":self.tl_new()
        elif act=="tl_next":self.tl_switch((self.tl_i+1)%len(self.tl_tabs))
        elif act=="tl_prev":self.tl_switch((self.tl_i-1)%len(self.tl_tabs))
        elif act=="tl_close":self.tl_close(self.tl_i)
        elif act=="export":self.export()
        elif act=="find":self.find_replace()
        elif act=="save":self.save()
        elif act=="open":self.load()
        elif act=="keys":self.open_keys()
    # ---- phim tat: hien tren nut / menu chuot phai / bang goc trai, gan lai trong «⌨ Phím tắt» ----
    def _tip(self,action,label):
        k=(self.__dict__.get("keys") or edit_keys.KeyMap()).text(action," hoặc ")
        return label+(" · "+k if k else "")
    def open_keys(self):
        return edit_keys.open_dialog(self)
    def keys_changed(self):
        """Bang phim vua doi: cap nhat meo cua nut, nhan cong tac, bang tom tat."""
        for action,(b,icon,label) in self._key_tips.items():
            try:b.set_icon(icon,tip=self._tip(action,label))
            except (tk.TclError,AttributeError):pass
        try:self.keys_hint.configure(text=self.keys_text())
        except (AttributeError,tk.TclError):pass
        try:self.play.set_icon("play",tip=self._tip("play","Xem có tiếng"))
        except (AttributeError,tk.TclError):pass
    def _context_menu(self,e):
        """Chuot phai tren timeline / khung xem: chon dung khoi duoi chuot (timeline) roi hien cac viec kem phim tat dang gan."""
        if e.widget is self.timeline:
            top,bottom=getattr(self,"_track_bounds",(TLm.TRACK_TOP,float("inf")))
            for key,x,y,x2,y2,_ in reversed(getattr(self,"tboxes",())):
                if x<=e.x<=x2 and y<=e.y<=y2 and top<=e.y<bottom and not self._locked(key,say=False):
                    if key not in (self._group_selection or ()):
                        self._group_selection=frozenset();self._multi=None;self.sel=key;self.inspect();self.draw_timeline();self.draw()
                    break
        m=self._new_menu();km=self.keys
        def item(label,action,fn,on=True):
            m.add_command(label=label,command=fn,accelerator=km.text(action) or "",state="normal" if on else "disabled")
        has=bool(self.sel or self._group_selection)
        item("Cắt trái","cut_head",lambda:self.cut_at_playhead("head"))
        item("Cắt đôi","split",lambda:self.cut_at_playhead("split"))
        item("Cắt phải","cut_tail",lambda:self.cut_at_playhead("tail"))
        item("Lật ngang","flip",self.flip_clip)
        if self.sel and self.sel[0]=="clips":
            m.add_command(label="Cắt khung…",command=self.crop_dialog)
            m.add_command(label="Đóng băng khung hình",command=self.freeze_frame)
            m.add_command(label="Lưu khung hình thành ảnh…",command=self.save_frame_dialog)
            m.add_command(label="Tách âm thanh",command=self.detach_audio)
            m.add_command(label="Phát ngược",command=self.reverse_clip)
        if self.sel and self.sel[0] in ("clips","audio"):
            m.add_command(label="Tách giọng và nhạc",command=self.split_vocals)
        m.add_separator()
        item("Sao chép clip","copy",self.copy_main_clips,has)
        item("Dán clip","paste",self.paste_main_clips,bool(self.__dict__.get("_clip_clipboard")))
        item("Sao chép thuộc tính","copy_attrs",self.copy_attrs,has)
        item("Dán thuộc tính","paste_attrs",self.paste_attrs,has)
        o=self.current() if self.sel and self.sel[0]=="layers" else None
        if o is not None and o.get("kind") in ("image","video"):
            m.add_separator()
            m.add_command(label="Đưa xuống dưới phụ đề" if o.get("top") else "Đưa lên trên phụ đề",command=self.toggle_top)
        m.add_separator()
        item("Xóa","delete",self.remove,has)
        item("Hoàn tác","undo",self.do_undo)
        item("Làm lại","redo",self.do_redo)
        m.add_separator()
        m.add_command(label="⌨ Phím tắt…",command=self.open_keys,accelerator=km.text("keys") or "")
        try:m.tk_popup(e.x_root,e.y_root)
        finally:m.grab_release()
        return "break"
    # ---- khung hinh chinh (keyframe) kieu CapCut (2.6.39)
    def _kf_sound(self):
        """Dang chinh tieng (line am thanh, hoac tab «Âm thanh» cua clip) -> diem am luong; khong thi diem ve hinh."""
        return bool(self.sel) and (self.sel[0]=="audio" or (self.sel[0]=="clips" and self.__dict__.get("_clip_tab")=="audio"))
    def _kf_target(self):
        """(doi tuong, la clip?, giay tai vach phat tinh tu dau doi tuong) cua clip / lop / line am thanh dang chon co the dat diem; None neu khong."""
        if not self.sel:return None
        g,i=self.sel
        try:o=self.p[g][i]
        except (KeyError,IndexError,TypeError):return None
        if g=="clips":
            if o.get("gap") or (self._kf_sound() and not o.get("audio")):return None
            starts,_,_=self._clip_table()
            st=starts[i] if i<len(starts) else 0.;d=core.amount(o)
            return (o,True,core.clamp(self.t-st,0,d))
        if g=="audio" or (g=="layers" and o.get("kind") in ("image","video","text","blur")):
            st=float(o.get("start",0));en=float(o.get("end",st))
            return (o,False,core.clamp(self.t-st,0,max(0,en-st)))
        return None
    def _kf_keys(self,o,clip):
        """Cac thuoc tinh ma nut ◆ ghi vao diem cho doi tuong dang chon."""
        if self._kf_sound():return ("gain",)
        keys=edit_keyframes.keys_for(o,clip)
        if o.get("kind")=="video" and o.get("audio") and (core.clamp(o.get("gain",0),0,2)>.001 or edit_keyframes.keyed(o,"gain")):keys=keys+("gain",)
        return keys
    def _kf_snapshot(self,o,clip,keys):
        vals=edit_keyframes.snapshot(o,clip,keys)
        if "gain" in keys and self.sel and self.sel[0]=="clips":vals["gain"]=core.clip_gain(o,self.p.get("source_gain",.25))
        return vals
    def _kf_follow(self):
        """Doi tuong co diem: ghi gia tri tai vach phat vao o thuoc tinh (keo / thu phong tiep tu dung cho dang thay)."""
        tg=self._kf_target()
        if tg is None:return
        o,clip,t=tg
        if not o.get("kf"):return
        key=(id(o),round(t,3))
        if self.__dict__.get("_kf_last")==key:return
        self._kf_last=key
        for k in edit_keyframes.VISUAL+edit_keyframes.SOUND_KEYS:
            if edit_keyframes.keyed(o,k):edit_keyframes.assign(o,k,edit_keyframes.value(o,k,t,clip))
        self._kf_show(o)
    def _kf_show(self,o):
        """Cac o / thanh keo cua bang thuoc tinh chay theo gia tri tai vach phat."""
        fields=self.__dict__.get("fields") or {};bars=self.__dict__.get("slide_vars") or {}
        was=self.__dict__.get("_filling",False);self._filling=True
        try:
            for k,name,scale in (("gain","gain",1.),("opacity","opacity",100.),("rot","rot",1.),("zoom","zoom",100.),("ox","ox",100.),("oy","oy",100.)):
                if not edit_keyframes.keyed(o,k) or (k=="rot" and o.get("kind")=="text"):continue
                v=round(edit_keyframes.current(o,k)*scale,3 if k=="gain" else 1)
                if name in fields:fields[name].set("%g"%v)
                if name in bars:bars[name].set(round(v))
        except (tk.TclError,ValueError):pass
        finally:self._filling=was
    def _kf_sync(self):
        """Vua chinh / keo xong ma doi tuong da co diem: thuoc tinh nao doi thi luu vao diem tai vach phat (chua co thi them diem moi), kieu CapCut."""
        tg=self._kf_target()
        if tg is None:return
        o,clip,t=tg
        if not o.get("kf"):return
        changed={};tracked=bool(o.get("track")) and edit_keyframes.keyed(o,("x","y"))
        if tracked:                                       # «Bám theo vật»: keo lop = doi khoang cach toi vat, ca duong di doi theo
            dx=edit_keyframes.current(o,"x")-edit_keyframes.value(o,"x",t,clip);dy=edit_keyframes.current(o,"y")-edit_keyframes.value(o,"y",t,clip)
            if abs(dx)>1e-4 or abs(dy)>1e-4:edit_track.move(o,dx,dy);self._kf_last=None
        for group in (tuple(k for k in edit_keyframes.keys_for(o,clip) if k!="gain" and not (tracked and k in ("x","y"))),edit_keyframes.SOUND_KEYS):
            if not group or not edit_keyframes.keyed(o,group):continue
            vals=self._kf_snapshot(o,clip,group)
            if any(abs(v-edit_keyframes.value(o,k,t,clip))>1e-4 for k,v in vals.items()):changed.update(vals)
        if not changed:return
        edit_keyframes.set_key(o,t,changed);self._kf_last=(id(o),round(t,3))
        self._paint_kf();self.draw_timeline()
    def _paint_kf(self):
        tg=self._kf_target()
        if tg is None:return
        o,clip,t=tg
        keys=self._kf_keys(o,clip)
        n=sum(1 for p in edit_keyframes.points(o) if any(k in p for k in keys));here=edit_keyframes.at(o,t,keys) is not None
        try:
            self.kf_btn.configure(text="◇ Bỏ điểm này" if here else "◆ Thêm điểm")
            what="âm lượng" if keys==("gain",) else "thu phóng, vị trí" if clip else "vị trí" if o.get("kind")=="blur" else ("vị trí, cỡ chữ, độ mờ, xoay" if o.get("kind")=="text" else "vị trí, kích thước, độ mờ, xoay")
            self.kf_info.configure(text=(f"{n} điểm ({what}). Dời vạch phát rồi chỉnh: tự thêm điểm." if n else f"Thêm điểm rồi dời vạch phát và chỉnh {what}: đổi dần giữa các điểm."))
        except (tk.TclError,AttributeError):pass
    def toggle_keyframe(self):
        if self._export_lock():return
        tg=self._kf_target()
        if tg is None:self.message.set("Chọn clip, ảnh, video chồng, chữ hoặc line âm thanh để thêm khung hình chính.");return
        o,clip,t=tg
        self._kf_follow()
        self.checkpoint()
        keys=self._kf_keys(o,clip)
        if edit_keyframes.at(o,t,keys) is not None:
            edit_keyframes.remove_key(o,t,keys);self.message.set("Đã bỏ khung hình chính ở vạch phát.")
        else:
            edit_keyframes.set_key(o,t,self._kf_snapshot(o,clip,keys));self.message.set("Đã thêm khung hình chính ở vạch phát. Dời vạch phát rồi chỉnh để thêm điểm tiếp.")
        self._kf_last=(id(o),round(t,3));self._paint_kf();self.draw_timeline();self.draw();self._autosave_soon()
    def kf_jump(self,d):
        tg=self._kf_target()
        if tg is None:return
        o,clip,t=tg
        keys=self._kf_keys(o,clip)
        pts=[p["t"] for p in edit_keyframes.points(o) if any(k in p for k in keys)]
        nxt=[p for p in pts if (p>t+1e-3 if d>0 else p<t-1e-3)]
        if not nxt:return
        tt=min(nxt) if d>0 else max(nxt)
        base=self.t-t
        self.t=base+tt;self.scale.set(self.t);self.reveal_playhead();self._kf_follow();self.inspect();self.draw_timeline();self.draw()
    # ---- cong cu clip kieu CapCut (2.6.37)
    # ---- «Bám theo vật» (kieu CapCut «Theo dõi»)
    def start_track(self):
        """Bat che do keo khung quanh vat tren khung xem; bam lan nua de thoi."""
        if self.__dict__.get("_track_pick") is not None:return self.stop_track_pick("Đã thôi chọn vật.")
        if self._export_lock():return
        if self.__dict__.get("_track_job") is not None:
            self._track_job.set();self.message.set("Đang dừng bám theo vật…");return
        if not self.sel or self.sel[0]!="layers" or self._locked(self.sel):self.message.set("Chọn chữ, nhãn dán, ảnh hoặc khung che mờ trước.");return
        o=self.p["layers"][self.sel[1]]
        i=self._clip_index_at(self.t)
        if i<0:self.message.set("Đặt vạch phát lên đoạn video có vật cần bám.");return
        if not float(o.get("start",0))<=self.t<float(o.get("end",0)):self.message.set("Đưa vạch phát vào trong khoảng thời gian của lớp đang chọn.");return
        self.on_hide()
        self._track_pick=(o,None)
        self.track_btn.configure(text="Thôi chọn")
        self.preview.configure(cursor="crosshair")
        self.message.set("Kéo một khung quanh vật cần bám trên khung xem.")
    def stop_track_pick(self,text=None):
        self._track_pick=None
        try:
            self.preview.delete("trackbox");self.preview.configure(cursor="")
            if self.__dict__.get("_track_job") is None:self.track_btn.configure(text="Bám theo vật")
        except tk.TclError:pass
        if text:self.message.set(text)
    def _track_drag(self,e,done=False):
        o,start=self._track_pick
        gx,gy,gw,gh=self.geom()
        px=core.clamp(e.x,gx,gx+gw);py=core.clamp(e.y,gy,gy+gh)
        if start is None:self._track_pick=(o,(px,py));return
        self.preview.delete("trackbox")
        if not done:self.preview.create_rectangle(start[0],start[1],px,py,outline=MINT,width=2,tags="trackbox");return
        x0,x1=sorted((start[0],px));y0,y1=sorted((start[1],py))
        if x1-x0<8 or y1-y0<8:
            self._track_pick=(o,None);self.message.set("Khung nhỏ quá — kéo lại cho trùm cả vật.");return
        self.stop_track_pick()
        self.track_object(o,((x0+x1)/2-gx)/gw,((y0+y1)/2-gy)/gh,(x1-x0)/gw,(y1-y0)/gh)
    def track_object(self,o,cx,cy,bw,bh):
        """Chay nen: bam vat trong clip o vach phat (phan trung voi thoi gian cua lop) roi ghi diem x, y cho lop."""
        i=self._clip_index_at(self.t)
        if i<0:return
        import copy
        starts,_,_=self._clip_table()
        a=starts[i];b=a+core.amount(self.p["clips"][i])
        a=max(a,float(o.get("start",0)));b=min(b,float(o.get("end",b)))
        t=core.clamp(self.t,a,max(a,b-.001))
        if b-a<.15:self.message.set("Đoạn trùng giữa lớp và video ngắn quá để bám.");return
        now=edit_keyframes.apply_layer(o,t-float(o.get("start",0)))
        held=o.get("track")
        if o.get("kind")=="blur":x,y=cx,cy                # che mo: che dung khung vua keo
        elif held:x,y=cx+held["dx"],cy+held["dy"]         # bam lai: giu khoang cach toi vat nhu cu
        else:x,y=float(now.get("x",.5)),float(now.get("y",.5))
        if held:a=t                                       # bam lai tu cho lech: chi chay tiep ve sau, giu doan truoc
        try:ff=self.ff()
        except Exception as e:self.err(e);return
        project=copy.deepcopy(self.p);token=self._track_job=threading.Event()
        self.track_btn.configure(text="Dừng bám")
        self.message.set("Đang bám theo vật…")
        def say(f):self.q.put(("call",lambda:self.message.set("Đang bám theo vật… %d%%"%round(f*100)) if self.__dict__.get("_track_job") is token else None))
        def work():
            try:
                path=edit_track.track(ff,project,t,a,b,(cx,cy,bw,bh),token,say)
                self.q.put(("call",lambda:self._track_done(token,o,path,t,(x,y),(cx,cy,bw,bh))))
            except InterruptedError:
                self.q.put(("call",lambda:self._track_end(token,"Đã dừng bám theo vật.")))
            except Exception as e:
                self.q.put(("call",lambda e=e:self._track_end(token,"Chưa bám được: "+str(e)[:160])))
        threading.Thread(target=work,daemon=True).start()
    def _track_end(self,token,text):
        if self.__dict__.get("_track_job") is not token:return False
        self._track_job=None
        try:self.track_btn.configure(text="Bám theo vật")
        except tk.TclError:pass
        self.message.set(text)
        return True
    def _track_done(self,token,o,path,t,at,box):
        if self.__dict__.get("_track_job") is not token:return
        if token.is_set() or not any(l is o for l in self.p["layers"]) or self.rendering:
            self._track_end(token,"Đã bỏ kết quả bám (lớp đã đổi trong lúc chạy).");return
        start=float(o.get("start",0));end=float(o.get("end",start))
        try:pts=edit_track.layer_points(path,t,start,end,*at)
        except ValueError as e:self._track_end(token,str(e));return
        self.checkpoint()
        if o.get("kind")=="blur":o["w"],o["h"]=max(.02,box[2]),max(.02,box[3])
        edit_track.apply(o,pts,(at[0]-box[0],at[1]-box[1]))
        lost=sum(1 for v in path if not v[3])/max(1,len(path))
        self._kf_last=None
        self._track_end(token,"Đã bám theo vật"+(" (có đoạn mất dấu, xem lại)" if lost>.08 else "")+". Lệch chỗ nào: đưa vạch phát tới đó, bấm «Bám theo vật» và khoanh lại.")
        self.refresh()
    def clear_track(self):
        if self._export_lock() or not self.sel or self.sel[0]!="layers" or self._locked(self.sel):return
        o=self.p["layers"][self.sel[1]]
        if not edit_keyframes.keyed(o,("x","y")):self.message.set("Lớp này chưa bám theo vật.");return
        now=edit_keyframes.apply_layer(o,core.clamp(self.t-float(o.get("start",0)),0,max(0,float(o.get("end",0))-float(o.get("start",0)))))
        self.checkpoint()
        o["x"],o["y"]=now.get("x",o.get("x",.5)),now.get("y",o.get("y",.5))
        edit_track.clear(o);self._kf_last=None
        self.refresh();self.message.set("Đã bỏ bám: lớp đứng yên tại vị trí đang thấy.")
    def _main_clip(self):
        if not (self.sel and self.sel[0]=="clips"):return None
        try:c=self.p["clips"][self.sel[1]]
        except IndexError:return None
        return None if c.get("gap") else c
    def set_clip_flag(self,key,on):
        if self._export_lock():return
        c=self._main_clip()
        if c is None:return
        if bool(c.get(key))==bool(on):return self._multi_force((key,))
        self.checkpoint()
        if on:c[key]=True
        else:c.pop(key,None)
        self.message.set({"dn":"Giảm tiếng ồn tiếng gốc của clip: ","ln":"Chuẩn hóa độ lớn tiếng gốc (nghe ở bản xuất): ","stab":"Ổn định hình (chống rung): "}[key]+("bật." if on else "tắt."))
        self._autosave_soon();self.draw_timeline()
        if key=="stab":self.frame_key=None;self.draw()
    def set_blend(self,mode):
        """Đổi chế độ hòa trộn của ảnh / video chồng đang chọn (một bước hoàn tác)."""
        if self._export_lock() or not (self.sel and self.sel[0]=="layers"):return
        o=self.current()
        if o is None or o.get("kind") not in ("image","video") or edit_blend.get(o)==mode:return
        self.checkpoint()
        if mode:o["blend"]=mode
        else:o.pop("blend",None)
        self.blend_btn.configure(text=edit_blend.NAMES[edit_blend.get(o)]+"  ▾")
        self._autosave_soon();self.draw()
    def set_layer_key(self):
        if self._export_lock():return
        if not (self.sel and self.sel[0]=="layers"):return
        o=self.current()
        if o is None or o.get("kind")!="video":return
        v=self.ck_var.get();sim=round(float(self.ck_sim.get()),3)
        if (o.get("ck") or "Không")==v and abs(float(o.get("ck_sim",.14))-sim)<.001:return
        self.checkpoint()
        if v in core.CHROMA:o["ck"]=v;o["ck_sim"]=sim
        else:o.pop("ck",None);o.pop("ck_sim",None)
        self._autosave_soon();self.draw()
    def crop_dialog(self):
        """✂ Cat khung clip (kieu CapCut «Cắt»): 4 thanh keo trai / tren / phai / duoi + ty le co san; xem ngay tren khung xem."""
        if self._export_lock():return
        c=self._main_clip()
        if c is None:self.message.set("Chọn một clip trên hàng Video để cắt khung.");return
        old=list(core.clip_crop(c));self.checkpoint()
        top=tk.Toplevel(self);top.title("Cắt khung");top.configure(bg=PANEL);top.transient(self.winfo_toplevel());top.resizable(False,False)
        vars_=[tk.DoubleVar(value=round(v*100,1)) for v in old]
        def push(*_):
            vals=[core.clamp(v.get()/100.,0,.45) for v in vars_]
            if vals[0]+vals[2]>.9:vals[2]=.9-vals[0]
            if vals[1]+vals[3]>.9:vals[3]=.9-vals[1]
            if max(vals)<.001:c.pop("crop",None)
            else:c["crop"]=[round(v,4) for v in vals]
            self.frame_key=None;self.draw()
        for i,name in enumerate(("Trái","Trên","Phải","Dưới")):
            r=tk.Frame(top,bg=PANEL);r.pack(fill="x",padx=12,pady=2)
            tk.Label(r,text=name,bg=PANEL,fg=WHITE,width=6,anchor="w",font=FONTS).pack(side="left")
            edit_slider.GlossSlider(r,vars_[i],0,45,step=.5,fmt="%g",default=0,live=push,width=260).pack(side="left")
        def ratio(rw,rh):
            store=self._tl_store()
            try:sw,sh=core.probe(self.ff(),c["path"])["size"]
            except Exception:sw,sh=(16,9)
            want=rw/rh;have=sw/max(1,sh)
            for v in vars_:v.set(0)
            if have>want:cut=(1-want/have)/2*100;vars_[0].set(round(cut,1));vars_[2].set(round(cut,1))
            elif have<want:cut=(1-have/want)/2*100;vars_[1].set(round(cut,1));vars_[3].set(round(cut,1))
            push()
        rr=tk.Frame(top,bg=PANEL);rr.pack(fill="x",padx=12,pady=(6,2))
        for lb,(a,b) in (("9:16",(9,16)),("16:9",(16,9)),("1:1",(1,1)),("4:3",(4,3)),("3:4",(3,4))):
            T.Btn(rr,lb,lambda a=a,b=b:ratio(a,b),kind="soft",padx=7,pady=3,font=FONTS).pack(side="left",padx=(0,5))
        br=tk.Frame(top,bg=PANEL);br.pack(fill="x",padx=12,pady=(8,10))
        def reset():
            for v in vars_:v.set(0)
            push()
        def done():
            top.destroy();self._autosave_soon();self.draw_timeline();self.message.set("Đã cắt khung clip (Ctrl+Z để bỏ).")
        T.Btn(br,"Đặt lại",reset,kind="soft",padx=10,pady=4,font=FONTS).pack(side="left")
        T.Btn(br,"Xong",done,padx=14,pady=4,font=FONTS).pack(side="right")
        top.protocol("WM_DELETE_WINDOW",done)
        self.__dict__["_crop_top"]=top
    def _tool_clip(self):
        c=None if self.__dict__.get("_multi") and self._multi_valid() else self._main_clip()
        start=0.
        for i,cc in enumerate(self.p["clips"]):
            d=core.amount(cc)
            if (c is not None and cc is c) or (c is None and start<=self.t<start+d and not cc.get("gap")):return i,start
            start+=d
        return None,0.
    def _work_dir(self):
        import appinfo
        d=Path(os.path.expanduser("~"))/appinfo.DATA_DIR/"edit_media";d.mkdir(parents=True,exist_ok=True);return d
    def freeze_frame(self,seconds=3.):
        """❄ Dong bang khung hinh (kieu CapCut «Đóng băng»): chup khung o vach phat thanh anh, tach clip va chen anh 3 giay vao giua."""
        if self._export_lock():return
        i,start=self._tool_clip()
        if i is None:self.message.set("Đặt vạch phát lên một clip trên hàng Video.");return
        c=self.p["clips"][i]
        if Path(c["path"]).suffix.lower() in core.PICTURE:self.message.set("Clip này đã là ảnh.");return
        src=float(c.get("in",0))+max(0.,self.t-start)*core.clip_speed(c)
        png=self._work_dir()/f"freeze_{int(time.time()*1000)}.png"
        try:
            core.run([self.ff(),"-hide_banner","-nostdin","-y","-loglevel","error","-ss",f"{src:.3f}","-i",c["path"],"-frames:v","1",os.fspath(png)])
            if not png.is_file():raise ValueError("Không chụp được khung hình.")
        except Exception as e:self.err(e);return
        frz={k:v for k,v in c.items() if k not in ("speed","fi","fo","tr","trd","dn","stab","audio","gain")}
        frz.update(path=os.fspath(png),**{"in":0.,"out":float(seconds)},max=3600.,audio=False,label="Đóng băng")
        self.checkpoint()
        a=float(c.get("in",0));b=float(c.get("out",a))
        if src-a<.04:self.p["clips"].insert(i,frz);sel=i
        elif b-src<.04:self.p["clips"].insert(i+1,frz);sel=i+1
        else:
            left=dict(c,**{"out":src});right=dict(c,**{"in":src});left.pop("fo",None);right.pop("fi",None)
            self.p["clips"][i:i+1]=[left,frz,right];sel=i+1
        self.sel=("clips",sel);self.refresh();self.message.set("Đã đóng băng khung hình 3 giây ở vạch phát (kéo mép để đổi độ dài).")
    def save_frame_dialog(self):
        """📷 Luu khung hinh dang xem thanh anh (kieu CapCut «Xuat khung hinh»): cung do phan giai voi du an, co chu va lop chong nhu ban xuat."""
        if not self.p["clips"]:self.message.set("Chưa có hình để lưu. Thêm một clip trước.");return
        import edit_export_ui
        saved=edit_export_ui.load_settings()                                          # nho thu muc lan truoc: anh cua cung bai nam canh nhau
        where=saved.get("frame_folder") or str(Path(os.path.expanduser("~"))/"Pictures")
        name=edit_names.next_numbered(where,self.piece_name())+".png"
        path=filedialog.asksaveasfilename(parent=self,title="Lưu khung hình",defaultextension=".png",initialdir=where if os.path.isdir(where) else None,initialfile=name,filetypes=[("Ảnh PNG","*.png"),("Ảnh JPG","*.jpg")])
        if not path:return
        saved["frame_folder"]=str(Path(path).parent);edit_export_ui.save_settings(saved)
        import copy
        p=copy.deepcopy(self.p);t=self.t
        try:ff=self.ff()
        except Exception as e:self.err(e);return
        self.message.set("Đang lưu khung hình…")
        def work():
            try:
                core.save_frame(ff,p,t,path)
                self.q.put(("call",lambda:self.message.set("Đã lưu ảnh: "+path)))
            except Exception as e:
                self.q.put(("call",lambda e=e:self.message.set("Chưa lưu được khung hình: "+str(e)[:160])))
        threading.Thread(target=work,daemon=True).start()
    def piece_name(self):
        """Tên bài đang làm (tên dự án, chưa đặt tên thì tên video): dùng đặt tên ảnh khung hình, video xuất, phụ đề."""
        try:project=self.projects.name_of(self.projects.cur)
        except Exception:project=""
        return edit_names.piece_name(project,self.p)
    def detach_audio(self):
        """♪ Tach am thanh (kieu CapCut «Tách âm thanh»): tieng goc cua clip thanh mot line am thanh rieng (keo / cat / chinh rieng), clip tat tieng."""
        if self._export_lock():return
        i,start=self._tool_clip()
        if i is None:self.message.set("Chọn một clip trên hàng Video.");return
        c=self.p["clips"][i]
        if not c.get("audio") or Path(c["path"]).suffix.lower() in core.PICTURE:self.message.set("Clip này không có tiếng.");return
        a=float(c.get("in",0));b=float(c.get("out",a));sp=core.clip_speed(c)
        wav=self._work_dir()/f"audio_{int(time.time()*1000)}.wav"
        try:
            core.run([self.ff(),"-hide_banner","-nostdin","-y","-loglevel","error","-ss",f"{a:.3f}","-t",f"{b-a:.3f}","-i",c["path"],"-vn",
                      "-af","aresample=48000,aformat=channel_layouts=stereo"+core.tempo_chain(sp)+core.denoise_chain(c),"-c:a","pcm_s16le",os.fspath(wav)])
            info=core.probe(self.ff(),os.fspath(wav))
            if not info["dur"]:raise ValueError("Không tách được tiếng của clip.")
        except Exception as e:self.err(e);return
        g=core.clip_gain(c,self.p.get("source_gain",.25))
        self.checkpoint()
        self.p["audio"].append(dict(kind="audio",path=os.fspath(wav),start=start,end=start+info["dur"],raw=info["dur"],gain=core.clamp(g,0,core.VOICE_GAIN_MAX) or 1.,speed=1.,pitch=False,role="music",label="Âm thanh tách · "+Path(c["path"]).name))
        c["gain"]=0.
        self.sel=("audio",len(self.p["audio"])-1);self.refresh();self.message.set("Đã tách tiếng gốc thành line âm thanh riêng; clip đã tắt tiếng.")
    def auto_cut_dialog(self):
        """Tự cắt khoảng lặng (và tiếng «ờ, à, ừm») trên hàng Video: clip đang chọn, hoặc cả hàng nếu không chọn clip nào."""
        if self.rendering or self.scan_token or self.aligning:return self.err("Chờ việc đang chạy xong rồi cắt.")
        if not self.p["clips"]:return self.err("Thêm video lên hàng Video trước.")
        if TLm.lane_state(self.p,0).get("lock"):return self.message.set("Hàng «Video» đang khóa — mở khóa rồi cắt.")
        ids=[self.sel[1]] if self.sel and self.sel[0]=="clips" else list(range(len(self.p["clips"])))
        w=tk.Toplevel(self);w.title("Tự cắt khoảng lặng");w.transient(self.winfo_toplevel());w.configure(bg=PANEL);w.resizable(False,False)
        box=tk.Frame(w,bg=PANEL);box.pack(padx=16,pady=12)
        tk.Label(box,text="Clip đang chọn" if len(ids)==1 and self.sel else "Cả hàng Video (%d clip)"%len(ids),bg=PANEL,fg=WHITE,font=FONTB,anchor="w").pack(fill="x",pady=(0,6))
        vals={}
        for key,cap,lo,hi,step,d in (("min","Cắt quãng lặng dài hơn (giây)",.2,2.,.05,.6),("pad","Chừa lại mỗi đầu (giây)",0.,.4,.01,.12)):
            tk.Label(box,text=cap,bg=PANEL,fg=MUTED,font=FONTS,anchor="w").pack(fill="x")
            v=vals[key]=tk.StringVar(w,"%g"%d)
            edit_slider.GlossSlider(box,v,lo,hi,step=step,fmt="%.2f",default=d,width=300).pack(fill="x",pady=(0,6))
        filler=tk.BooleanVar(w,False);follow=tk.BooleanVar(w,bool(self.__dict__.get("snap_link",True)));audio=tk.BooleanVar(w,False)
        Switch(box,"Cắt cả tiếng «ờ, à, ừm» (máy phải nghe lời, lâu hơn)",filler,font=FONTS).pack(anchor="w",pady=2)
        Switch(box,"Dời phụ đề và lớp phủ theo",follow,font=FONTS).pack(anchor="w",pady=2)
        if self.p["audio"]:Switch(box,"Cắt luôn giọng / nhạc ở cùng chỗ",audio,font=FONTS).pack(anchor="w",pady=2)
        def go():
            def num(k,d):
                try:return float(str(vals[k].get()).replace(",","."))
                except ValueError:return d
            opts=dict(min_len=core.clamp(num("min",.6),.2,5),pad=core.clamp(num("pad",.12),0,.5),filler=filler.get(),follow=follow.get(),audio=audio.get())
            w.destroy();self.auto_cut(ids,**opts)
        row=tk.Frame(box,bg=PANEL);row.pack(fill="x",pady=(8,0))
        self._button(row,"Cắt",go,accent=True).pack(side="right");self._button(row,"Hủy",w.destroy).pack(side="right",padx=6)
        self._auto_cut_go=go
        edit_ask.place_over_app(w,self)
        return w
    def auto_cut(self,ids,min_len=.6,pad=.12,filler=False,follow=True,audio=False):
        """Nghe từng clip trong `ids` ở luồng nền rồi cắt bỏ quãng lặng (một bước hoàn tác)."""
        if self.rendering or self.scan_token or self.aligning:return self.err("Chờ việc đang chạy xong rồi cắt.")
        try:
            ff=self.ff()
            asr=None
            if filler:
                from smartcut import asr
                import edit_autosub
                if not asr.have():return self.err("Chưa có thư viện nghe giọng (faster-whisper) trong bản cài này: tắt «ờ, à» rồi cắt riêng khoảng lặng.")
        except Exception as e:return self.err(e)
        self.on_hide()
        self.aligning=True;clips=copy.deepcopy(self.p["clips"])
        self.cancel=threading.Event();token=self.cancel
        self.stop_btn.configure(state="normal",text="Hủy cắt");self.stop_btn.pack(side="right",padx=2);self.align_button.configure(state="disabled")
        self.message.set("Tự cắt: đang nghe…");self._bar_show("Tự cắt khoảng lặng");self.update_idletasks()
        opts=dict(follow=follow,audio=audio,min_len=min_len)
        def say(text):self.q.put(("status","Tự cắt: "+text))
        def work():
            try:
                tr=None
                if asr is not None:
                    want=edit_autosub.gpu_model(asr)
                    model,_=edit_autosub.pick_model(asr,want)
                    def tr(wav):
                        try:return asr.transcribe(wav,model=model,words=True,cancel=token.is_set)
                        except RuntimeError as e:
                            if "không có lời nào" in str(e):return {}
                            raise
                found={};words=0;silent=0
                for k,i in enumerate(ids):
                    if token.is_set():raise RuntimeError("Đã dừng")
                    say("đang nghe clip %d/%d…"%(k+1,len(ids)))
                    spans,n=edit_silence.analyse(ff,clips[i],min_len,pad,tr,token.is_set)
                    if spans is None:silent+=1
                    elif spans:found[i]=spans;words+=n
                res=(found,words,silent)
            except Exception as e:res=e
            self.q.put(("autocut_done",(token,clips,res,opts)))
        threading.Thread(target=work,daemon=True).start()
    def _autocut_done(self,token,clips,res,opts):
        self._bar_hide();self.aligning=False;self.stop_btn.pack_forget();self.stop_btn.configure(state="normal",text="Dừng xuất");self.align_button.configure(state="normal")
        if token.is_set():return self.message.set("Đã hủy tự cắt; bản dựng không đổi.")
        if isinstance(res,Exception):
            self.message.set("Chưa cắt được: "+str(res).splitlines()[0][:200]);return self.err(res)
        if self.p["clips"]!=clips:return self.message.set("Hàng Video vừa được sửa trong lúc nghe — bấm tự cắt lại.")
        found,words,silent=res
        new,removed,count=edit_silence.apply(clips,found,self.p.get("fps",30))
        if not count:
            return self.message.set("Clip không có tiếng nên không dò được khoảng lặng." if silent and not found else "Không thấy quãng lặng nào dài hơn %g giây."%opts["min_len"])
        ripple=TLm.Ripple(removed);linked={}
        if opts["follow"] or opts["audio"]:
            try:linked=ripple.tracks(self.p,() if opts["audio"] else {("audio",i) for i in range(len(self.p["audio"]))})
            except ValueError as exc:return self.message.set(str(exc))
            if not opts["follow"]:linked.pop("layers",None)
            if not opts["audio"]:linked.pop("audio",None)
        self.checkpoint();self.p["clips"]=new;self.p.update(linked)
        if self.p.get("marks"):self.p["marks"]=sorted({round(ripple.at(v),3) for v in self.marks()})
        if self.p.get("beatmarks"):self.p["beatmarks"]=sorted({round(ripple.at(v),3) for v in self.p["beatmarks"]})
        self.sel=None;self._group_selection=frozenset();self.t=min(ripple.at(self.t),core.length(self.p))
        self.refresh();self._autosave_soon()
        cut=sum(b-a for a,b in ripple.spans)
        self.message.set("Đã cắt %d chỗ, ngắn đi %.1f giây%s. Ctrl+Z để hoàn tác."%(count,cut,(" (có %d tiếng «ờ, à»)"%words) if words else ""))
    def clip_tool_menu(self,widget):
        m=self._new_menu()
        m.add_command(label="⚡ Tự cắt khoảng lặng, tiếng «ờ, à»…",command=self.auto_cut_dialog)
        m.add_command(label="＋ Dòng thời gian mới (dựng thêm một bản)",command=self.tl_new)
        m.add_command(label="✂ Cắt khung…",command=self.crop_dialog)
        m.add_command(label="❄ Đóng băng khung hình",command=self.freeze_frame)
        m.add_command(label="📷 Lưu khung hình thành ảnh…",command=self.save_frame_dialog)
        m.add_command(label="♪ Tách âm thanh",command=self.detach_audio)
        m.add_command(label="🎤 Tách giọng và nhạc",command=self.split_vocals)
        m.add_command(label="⏪ Phát ngược",command=self.reverse_clip)
        cm=tk.Menu(m,tearoff=False,bg=T.PANEL2,fg=T.TEXT,activebackground=T.mix(PANEL2,"#ffffff",.14),activeforeground="#ffffff",relief="flat",bd=0,font=T.FONT)
        for name in core.SPEED_CURVES:cm.add_command(label=name,command=lambda n=name:self.apply_curve(n))
        cm.add_separator();cm.add_command(label="Tùy chỉnh…",command=self.curve_dialog);cm.add_command(label="⊘ Bỏ đường cong",command=lambda:self.apply_curve(None))
        m.add_cascade(label="📈 Đường cong tốc độ",menu=cm)
        c=self._main_clip()
        if c is not None:
            m.add_separator()
            m.add_checkbutton(label="Giảm tiếng ồn",onvalue=True,offvalue=False,variable=self.clip_dn,command=lambda:self.set_clip_flag("dn",self.clip_dn.get()))
            m.add_checkbutton(label="Chuẩn hóa độ lớn tiếng gốc",onvalue=True,offvalue=False,variable=self.clip_ln,command=lambda:self.set_clip_flag("ln",self.clip_ln.get()))
            m.add_checkbutton(label="Ổn định hình (chống rung)",onvalue=True,offvalue=False,variable=self.clip_stab,command=lambda:self.set_clip_flag("stab",self.clip_stab.get()))
        m.add_separator()
        m.add_command(label="🔔 Hiệu ứng âm thanh…",command=lambda:self.sfx_menu(widget))
        self._popup(m,widget)
    def remove_person_bg(self):
        """👤 Xoa nen nguoi cho anh / video chong (mo hinh U^2-Net nguoi, chay card neu co). Anh: thay bang PNG trong suot; video: them video mat na."""
        if self._export_lock():return
        import edit_bgremove as BG
        if not BG.available():self.message.set("Bản cài thiếu mô hình xóa nền.");return
        o=self.current() if self.sel and self.sel[0]=="layers" else None
        if o is None or o.get("kind") not in ("image","video") or o.get("shape"):self.message.set("Chọn ảnh hoặc video chồng để xóa nền người.");return
        if self.__dict__.get("_bg_busy"):self.message.set("Đang xóa nền…");return
        ff=self.ff();d=self._work_dir();stamp=int(time.time()*1000)
        self._bg_busy=True;self.message.set("Đang xóa nền người…")
        import threading
        def work():
            try:
                if o["kind"]=="image":
                    src=o.get("bg_src") or o["path"];dest=d/f"xoanen_{stamp}.png"
                    BG.remove_image(src,dest)
                    self.q.put(("call",lambda:self._bg_done(o,dict(path=os.fspath(dest),bg_src=src))))
                else:
                    a=float(o.get("in",0));dur=max(.1,float(o["end"])-float(o["start"]))
                    dest=d/f"matna_{stamp}.mp4"
                    BG.mask_video(ff,o["path"],dest,a,dur,float(self.p.get("fps",30)),
                                  progress=lambda f:self.q.put(("call",lambda f=f:self.message.set("Xóa nền người: %d%%"%round(f*100)))))
                    self.q.put(("call",lambda:self._bg_done(o,dict(bgmask=os.fspath(dest),bgmask_in=a))))
            except Exception as e:
                self.q.put(("call",lambda e=e:self.message.set("Chưa xóa nền được: "+str(e)[:160])))
            finally:self._bg_busy=False
        threading.Thread(target=work,daemon=True).start()
    def _bg_done(self,o,upd):
        if self._export_lock():return
        if o not in self.p["layers"]:return
        import edit_bgremove as BG
        self.checkpoint();o.update(upd);self.refresh();self.draw();self._autosave_soon()
        self.message.set("Đã xóa nền người (chạy bằng %s). Bấm «Bỏ» để lấy lại nền."%BG.device_name())
    def undo_person_bg(self):
        if self._export_lock():return
        o=self.current() if self.sel and self.sel[0]=="layers" else None
        if o is None or not (o.get("bg_src") or o.get("bgmask")):self.message.set("Lớp này chưa xóa nền.");return
        self.checkpoint()
        if o.get("bg_src"):o["path"]=o.pop("bg_src")
        o.pop("bgmask",None);o.pop("bgmask_in",None)
        self.refresh();self.draw();self._autosave_soon();self.message.set("Đã lấy lại nền.")
    def cut_clip_bg(self,fill):
        """👤 Xoa nen nguoi cho clip hang Video: tao ban moi cua doan clip (nguoi tren nen `fill`), thay vao cho cu; «Lấy lại nền gốc» tra lai.
        Doi kieu nen sau do dung lai mat na da tinh nen nhanh."""
        job=self.__dict__.get("_cut_job")
        if job is not None:job.set();self.message.set("Đang dừng xóa nền…");return
        if self._export_lock():return
        import edit_bgremove as BG
        if not BG.available():self.message.set("Bản cài thiếu mô hình xóa nền.");return
        i,_=self._tool_clip()
        if i is None:self.message.set("Chọn một clip video trên hàng Video.");return
        c=self.p["clips"][i]
        if c.get("gap") or Path(c["path"]).suffix.lower() in core.PICTURE:self.message.set("Chỉ xóa nền được clip video (ảnh tĩnh: đưa lên hàng Ảnh rồi bấm «Xóa nền người»).");return
        if fill=="color":
            from tkinter import colorchooser
            fill=colorchooser.askcolor(color="#00b140",title="Màu nền",parent=self)[1]
            if not fill:return
        elif fill=="image":
            fill=filedialog.askopenfilename(title="Chọn ảnh nền",filetypes=[("Ảnh","*.jpg *.jpeg *.png *.webp *.bmp")],parent=self)
            if not fill:return
        held=c.get("cutout_src")
        if held and held.get("made")!=c["path"]:held=None
        a=float(c.get("in",0));b=float(c.get("out",a));dur=b-a
        if held:src,start,mask,mask_at,top=held["path"],held["in"]+a,held["mask"],held["mask_at"]+a,held["max"]
        else:src,start,mask,mask_at,top=c["path"],a,None,0.,c.get("max",b)
        try:ff=self.ff();d=self._work_dir()
        except Exception as e:self.err(e);return
        stamp=int(time.time()*1000);dest=d/f"khongnen_{stamp}.mp4";fps=min(30.,float(self.p.get("fps",30) or 30))
        token=self._cut_job=threading.Event();began=time.monotonic()
        self.message.set("Đang xóa nền… (bấm lại nút nền để dừng)")
        def show(f):
            if self.__dict__.get("_cut_job") is not token:return
            left=(time.monotonic()-began)/max(.02,f)*(1-f)
            self.message.set("Xóa nền: %d%%"%round(f*100)+(" · còn khoảng %d %s"%((round(left/60),"phút") if left>=90 else (max(1,round(left)),"giây")) if f>.03 else ""))
        def say(f):self.q.put(("call",lambda:show(f)))
        def work():
            nonlocal mask,mask_at
            try:
                have=bool(mask) and os.path.isfile(mask)
                if not have:
                    mask=os.fspath(d/f"matna_{stamp}.mp4");mask_at=0.
                    BG.mask_video(ff,src,mask,start,dur,fps,progress=lambda f:say(f*.9),cancel=token.is_set)
                BG.compose(ff,src,mask,dest,start,dur,fill,mask_at,progress=lambda f:say(f if have else .9+f*.1),cancel=token.is_set)
                info=core.probe(ff,os.fspath(dest))
                keep=dict(path=src,**{"in":start},max=top,mask=mask,mask_at=mask_at,made=os.fspath(dest),fill=fill)
                self.q.put(("call",lambda:self._cut_done(token,c,dest,info,keep)))
            except InterruptedError:
                self.q.put(("call",lambda:self._cut_end(token,"Đã dừng xóa nền.")))
            except Exception as e:
                self.q.put(("call",lambda e=e:self._cut_end(token,"Chưa xóa nền được: "+str(e)[:160])))
        threading.Thread(target=work,daemon=True).start()
    def _cut_end(self,token,text):
        if self.__dict__.get("_cut_job") is not token:return
        self._cut_job=None;self.message.set(text)
    def _cut_done(self,token,c,dest,info,keep):
        if self.__dict__.get("_cut_job") is not token:return
        dur=float(info.get("dur") or 0)
        i=next((k for k,x in enumerate(self.p["clips"]) if x is c),None)
        if i is None or self.rendering or dur<=.04:self._cut_end(token,"Đã bỏ kết quả xóa nền (clip đã đổi trong lúc chạy): bấm lại để chạy.");return
        self.checkpoint()
        self.p["clips"][i]=dict(c,path=os.fspath(dest),**{"in":0.,"out":dur},max=dur,cutout_src=keep)
        self.sel=("clips",i);self.refresh();self._autosave_soon()
        self._cut_end(token,"Đã xóa nền. Chưa sạch thì quay nơi nền trơn hơn; «Lấy lại nền gốc» để trả lại.")
    def restore_clip_bg(self):
        if self._export_lock():return
        i,_=self._tool_clip()
        c=self.p["clips"][i] if i is not None else None
        held=(c or {}).get("cutout_src")
        if not held or held.get("made")!=c["path"]:self.message.set("Clip này chưa xóa nền.");return
        if not os.path.isfile(held["path"]):self.message.set("Không còn thấy video gốc: "+Path(held["path"]).name);return
        self.checkpoint()
        a=held["in"]+float(c.get("in",0));b=held["in"]+float(c.get("out",0));top=max(float(held.get("max") or b),b)
        new=dict(c,path=held["path"],**{"in":a,"out":b},max=top);new.pop("cutout_src",None)
        self.p["clips"][i]=new;self.sel=("clips",i);self.refresh();self._autosave_soon();self.message.set("Đã lấy lại nền gốc.")
    def apply_curve(self,curve):
        """📈 Duong cong toc do kieu CapCut: ten kieu co san / danh sach diem (vi tri 0..1, toc do) / None = bo. Lam ban moi cua doan clip roi thay vao; Ctrl+Z tra lai."""
        if self._export_lock():return
        i,_=self._tool_clip()
        if i is None:self.message.set("Chọn một clip video trên hàng Video.");return
        c=self.p["clips"][i]
        if Path(c["path"]).suffix.lower() in core.PICTURE:self.message.set("Ảnh tĩnh không có tốc độ.");return
        base=c.get("curve_src")
        if curve is None:
            if not base:self.message.set("Clip này chưa có đường cong tốc độ.");return
            self.checkpoint()
            new={k:v for k,v in c.items() if k!="curve_src"};new.update(base.get("clip",{}))
            self.p["clips"][i]=new;self.sel=("clips",i);self.refresh();self._autosave_soon()
            self.message.set("Đã bỏ đường cong tốc độ (Ctrl+Z để lấy lại).");return
        pts=list(core.SPEED_CURVES.get(curve,())) if isinstance(curve,str) else [tuple(x) for x in curve]
        if not pts:return
        orig=(base or {}).get("clip") or {k:c[k] for k in ("path","in","out","max","audio") if k in c}
        if self.__dict__.get("_curving"):self.message.set("Đang làm đường cong tốc độ…");return
        a=float(orig.get("in",0));b=float(orig.get("out",a));ff=self.ff()
        dest=self._work_dir()/f"duongcong_{int(time.time()*1000)}.mkv"
        self._curving=True;self.message.set("Đang làm đường cong tốc độ…")
        import threading
        def work():
            try:
                core.curve_file(ff,orig["path"],dest,a,b,pts,audio=bool(orig.get("audio")),progress=lambda f:self.q.put(("call",lambda f=f:self.message.set("Đường cong tốc độ: %d%%"%round(f*100)))))
                info=core.probe(ff,os.fspath(dest))
                self.q.put(("call",lambda:self._curve_done(c,dest,info,orig,curve if isinstance(curve,str) else "Tùy chỉnh",pts)))
            except Exception as e:
                self.q.put(("call",lambda e=e:self.message.set("Chưa làm được đường cong tốc độ: "+str(e)[:160])))
            finally:self._curving=False
        threading.Thread(target=work,daemon=True).start()
    def _curve_done(self,c,dest,info,orig,name,pts):
        if self._export_lock():return
        if c not in self.p["clips"]:return
        i=self.p["clips"].index(c);dur=float(info.get("dur") or 0)
        if dur<=.04:self.message.set("Bản đường cong bị trống.");return
        self.checkpoint()
        new=dict(c,path=os.fspath(dest),**{"in":0.,"out":dur},max=dur,audio=bool(info.get("audio")),curve_src=dict(clip=orig,name=name,pts=[list(p) for p in pts]))
        new.pop("speed",None)
        self.p["clips"][i]=new;self.sel=("clips",i);self.refresh();self._autosave_soon()
        self.message.set("Đã áp đường cong tốc độ «%s» (clip dài %.1f giây). Ctrl+Z để lấy lại."%(name,dur))
    def curve_dialog(self):
        """Tu ve duong cong toc do: 6 diem keo len / xuong (0,1x .. 10x), kieu CapCut «Tùy chỉnh»."""
        c=self._main_clip()
        if c is None:self.message.set("Chọn một clip video trên hàng Video.");return
        import math as _m
        start=[list(p) for p in ((c.get("curve_src") or {}).get("pts") or ((0,1),(.2,1),(.4,1),(.6,1),(.8,1),(1,1)))]
        if len(start)!=6:start=[[u,core.curve_speed(start,u)] for u in (0,.2,.4,.6,.8,1)]
        top=tk.Toplevel(self);top.title("Đường cong tốc độ");top.configure(bg=PANEL);top.transient(self.winfo_toplevel());top.resizable(False,False)
        W_,H_,P=360,180,18
        cv=tk.Canvas(top,width=W_,height=H_,bg=PANEL2,highlightthickness=0);cv.pack(padx=12,pady=(12,4))
        ylog=lambda v:P+(H_-2*P)*(1-(_m.log10(core.clamp(v,.1,10))+1)/2)
        vlog=lambda y:10**((1-(core.clamp(y,P,H_-P)-P)/(H_-2*P))*2-1)
        drag={"k":None}
        def paint():
            cv.delete("all")
            for v,lab in ((10,"10×"),(1,"1×"),(.1,"0,1×")):
                yy=ylog(v);cv.create_line(P,yy,W_-P,yy,fill=FRAME,dash=(2,3));cv.create_text(P+2,yy-7,text=lab,fill=MUTED,font=(UI,7),anchor="w")
            xy=[(P+u*(W_-2*P),ylog(v)) for u,v in start]
            cv.create_line(*[q for pt in xy for q in pt],fill=MINT,width=2,smooth=True)
            for k,(xx,yy) in enumerate(xy):cv.create_oval(xx-6,yy-6,xx+6,yy+6,fill="#ffffff" if drag["k"]==k else MINT,outline="")
            info.configure(text="  ".join("%.1f×"%v for _,v in start))
        def press(e):
            xy=[(P+u*(W_-2*P),ylog(v)) for u,v in start]
            k=min(range(len(xy)),key=lambda k:abs(xy[k][0]-e.x)+abs(xy[k][1]-e.y));drag["k"]=k;move(e)
        def move(e):
            if drag["k"] is None:return
            start[drag["k"]][1]=round(vlog(e.y),2);paint()
        def up(e):drag["k"]=None;paint()
        cv.bind("<Button-1>",press);cv.bind("<B1-Motion>",move);cv.bind("<ButtonRelease-1>",up)
        info=tk.Label(top,text="",bg=PANEL,fg=MUTED,font=FONTS);info.pack()
        br=tk.Frame(top,bg=PANEL);br.pack(fill="x",padx=12,pady=(6,12))
        def reset():
            for p_ in start:p_[1]=1.
            paint()
        T.Btn(br,"Đặt lại",reset,kind="soft",padx=10,pady=4,font=FONTS).pack(side="left")
        T.Btn(br,"Áp dụng",lambda:(top.destroy(),self.apply_curve([tuple(p_) for p_ in start])),padx=14,pady=4,font=FONTS).pack(side="right")
        paint();self.__dict__["_curve_top"]=top
    def reverse_clip(self):
        """⏪ Phat nguoc clip hang Video (kieu CapCut «Đảo ngược»): tao ban dao (hinh + tieng) cua doan dang dung roi thay vao clip; Ctrl+Z tra lai."""
        if self._export_lock():return
        i,_=self._tool_clip()
        if i is None:self.message.set("Chọn một clip video trên hàng Video.");return
        c=self.p["clips"][i]
        if Path(c["path"]).suffix.lower() in core.PICTURE:self.message.set("Ảnh tĩnh không phát ngược được.");return
        if self.__dict__.get("_reversing"):self.message.set("Đang phát ngược…");return
        a=float(c.get("in",0));b=float(c.get("out",a));ff=self.ff()
        dest=self._work_dir()/f"nguoc_{int(time.time()*1000)}.mkv"
        self._reversing=True;self.message.set("Đang tạo bản phát ngược…")
        import threading
        def work():
            try:
                core.reverse_file(ff,c["path"],dest,a,b,audio=bool(c.get("audio")),progress=lambda f:self.q.put(("call",lambda f=f:self.message.set("Phát ngược: %d%%"%round(f*100)))))
                info=core.probe(ff,os.fspath(dest))
                self.q.put(("call",lambda:self._reverse_done(c,dest,info)))
            except Exception as e:
                self.q.put(("call",lambda e=e:self.message.set("Chưa phát ngược được: "+str(e)[:160])))
            finally:self._reversing=False
        threading.Thread(target=work,daemon=True).start()
    def _reverse_done(self,c,dest,info):
        if self._export_lock():return
        if c not in self.p["clips"]:return
        i=self.p["clips"].index(c);dur=float(info.get("dur") or 0)
        if dur<=.04:self.message.set("Bản phát ngược bị trống.");return
        self.checkpoint()
        new=dict(c,path=os.fspath(dest),**{"in":0.,"out":dur},max=dur,audio=bool(info.get("audio")),rev_of=c.get("rev_of") or c["path"])
        self.p["clips"][i]=new;self.sel=("clips",i);self.refresh();self._autosave_soon()
        self.message.set("Đã phát ngược clip (Ctrl+Z để lấy lại bản thường).")
    def split_vocals(self):
        """🎤 Tach giong / tach nhac (kieu CapCut): line am thanh hoac clip video -> hai line «Giọng» va «Nhạc» rieng; nguon tat tieng (Ctrl+Z lay lai).
        May co card thi chay card (DirectML / CUDA), khong thi CPU; chay ngam, tung doan nho nen nhe RAM."""
        if self._export_lock():return
        import edit_separate as SEP
        if not SEP.available():self.message.set("Bản cài thiếu mô hình tách giọng.");return
        if self.__dict__.get("_separating"):                                  # bam lan nua: dung (video dai tach lau)
            self._separating.set();self.message.set("Đang dừng tách giọng…");return
        ff=self.ff()
        if self.sel and self.sel[0]=="audio":
            try:a=self.p["audio"][self.sel[1]]
            except IndexError:return
            src,start_tl,kind=a["path"],float(a.get("start",0)),"audio"
            seg=dict(start=None,dur=None,af="")
            label=a.get("label") or Path(src).name
        else:
            i,start_tl=self._tool_clip()
            if i is None:self.message.set("Chọn line âm thanh hoặc clip video có tiếng.");return
            c=self.p["clips"][i];a=None
            if not c.get("audio") or Path(c["path"]).suffix.lower() in core.PICTURE:self.message.set("Clip này không có tiếng.");return
            x0=float(c.get("in",0));x1=float(c.get("out",x0));sp=core.clip_speed(c)
            src,kind=c["path"],"clip"
            seg=dict(start=x0,dur=x1-x0,af="aresample=44100"+core.tempo_chain(sp))
            label=Path(src).name
        stamp=int(time.time()*1000);d=self._work_dir()
        vo,mo=d/f"giong_{stamp}.wav",d/f"nhac_{stamp}.wav"
        try:total=(seg["dur"] or core.probe(ff,src)["dur"] or 0)
        except Exception:total=0
        token=self._separating=threading.Event();self.message.set("Đang tách giọng và nhạc («%s»)… Bấm «Tách giọng / nhạc» lần nữa để dừng."%label)
        def work():
            try:
                SEP.separate(ff,src,vo,mo,start=seg["start"],dur=seg["dur"],af=seg["af"],total=total,cancel=token.is_set,
                             progress=lambda f:self.q.put(("call",lambda f=f:self.message.set("Tách giọng và nhạc: %d%%"%round(f*100)))))
                dev=SEP.device_name()
                self.q.put(("call",lambda:self._vocals_done(kind,a if kind=="audio" else self.p["clips"][i],start_tl,vo,mo,label,dev)))
            except InterruptedError:
                self.q.put(("call",lambda:self.message.set("Đã dừng tách giọng.")))
            except Exception as e:
                self.q.put(("call",lambda e=e:self.message.set("Tách giọng chưa được: "+str(e)[:160])))
            finally:self._separating=False
        threading.Thread(target=work,daemon=True).start()
    def _vocals_done(self,kind,src,start,vo,mo,label,dev):
        if self._export_lock():
            self.message.set("Đã tách xong nhưng đang xuất video: tách lại sau khi xuất xong.");return
        try:dur=core.probe(self.ff(),os.fspath(vo))["dur"]
        except Exception as e:self.err(e);return
        self.checkpoint()
        if kind=="audio" and src in self.p["audio"]:
            base={k:v for k,v in src.items() if k not in ("path","label","raw","tts_rate","role")}
            raw=dur
            j=self.p["audio"].index(src)
            v=dict(base,path=os.fspath(vo),raw=raw,role="voice" if src.get("role")=="voice" else "music",label="Giọng · "+label)
            m=dict(base,path=os.fspath(mo),raw=raw,role="music",label="Nhạc · "+label)
            if "tts_rate" in src:v["tts_rate"]=m["tts_rate"]=src["tts_rate"]
            self.p["audio"][j:j+1]=[v,m];self.sel=("audio",j)
        else:
            g=core.clip_gain(src,self.p.get("source_gain",.25)) or 1.
            for name,path,role in (("Giọng",vo,"music"),("Nhạc",mo,"music")):
                self.p["audio"].append(dict(kind="audio",path=os.fspath(path),start=start,end=start+dur,raw=dur,gain=core.clamp(g,0,core.VOICE_GAIN_MAX),speed=1.,pitch=False,role=role,label=name+" · "+label))
            if src in self.p["clips"]:src["gain"]=0.
            self.sel=("audio",len(self.p["audio"])-2)
        self.refresh();self._autosave_soon()
        self.message.set("Đã tách giọng và nhạc thành hai line riêng (chạy bằng %s). Ctrl+Z để lấy lại."%dev)
    def sfx_menu(self,widget=None):
        """🔔 Kho hieu ung am thanh (tieng dong tu tong hop): chen o vach phat."""
        import edit_sfx
        m=self._new_menu()
        for key,name,_ in edit_sfx.SOUNDS:m.add_command(label=name,command=lambda k=key:self.add_sfx(k))
        try:
            w=widget or self
            m.tk_popup(w.winfo_rootx(),w.winfo_rooty()+(w.winfo_height() if widget else 40))
        finally:m.grab_release()
    def export_subs(self,path=None):
        """💾 Xuat phu de rieng (kieu CapCut): .srt co moc gio, .txt moi dong mot cau. Khong can xuat video."""
        text_layers=[l for l in self.p["layers"] if l.get("kind")=="text" and str(l.get("text","")).strip()]
        if not text_layers:self.message.set("Chưa có phụ đề để xuất.");return None
        if path is None:
            path=filedialog.asksaveasfilename(parent=self,title="Xuất phụ đề",defaultextension=".srt",
                                              filetypes=[("Phụ đề SRT","*.srt"),("Văn bản TXT","*.txt")],initialfile=self.piece_name()+".srt")
            if not path:return None
        path=Path(path)
        body=core.txt_text(text_layers) if path.suffix.lower()==".txt" else core.srt_text(text_layers)
        try:path.write_text(body,encoding="utf-8-sig" if path.suffix.lower()==".srt" else "utf-8")
        except OSError as e:self.err(e);return None
        self.message.set("Đã xuất %d dòng phụ đề ra %s."%(len(text_layers),path.name));return path
    def record_voice(self):
        """🎙 Ghi am giong (kieu CapCut): chon micro, bam ● Ghi, bam ■ Dung; file WAV chen vao hang Am thanh o vach phat."""
        if self._export_lock():return
        import edit_record as REC, threading
        if self.__dict__.get("_rec_win") is not None:
            try:self._rec_win.lift();return
            except tk.TclError:pass
        w=self._rec_win=tk.Toplevel(self);w.title("Ghi âm giọng");w.configure(bg=PANEL);w.resizable(False,False)
        def gone(_e=None):
            r=self.__dict__.get("_recorder")
            if r is not None:
                try:r.stop()
                except Exception:pass
            self._recorder=None;self._rec_win=None
        w.bind("<Destroy>",lambda e:gone() if e.widget is w else None)
        tk.Label(w,text="🎙 GHI ÂM GIỌNG",bg=PANEL,fg=MINT,font=(UI,9,"bold")).pack(anchor="w",padx=14,pady=(12,4))
        dev=tk.StringVar(w,value="Đang tìm micro…")
        box=ttk.Combobox(w,textvariable=dev,values=(),state="readonly",width=38);box.pack(padx=14,pady=4)
        clock=tk.Label(w,text="00:00",bg=PANEL,fg=WHITE,font=(UI,22,"bold"));clock.pack(pady=(6,2))
        info=tk.Label(w,text="Giọng ghi xong được chèn ở vạch phát.",bg=PANEL,fg=MUTED,font=FONTS);info.pack(padx=14)
        row=tk.Frame(w,bg=PANEL);row.pack(pady=(8,12))
        def found(names):
            if not w.winfo_exists():return
            box.configure(values=names)
            if names:dev.set(names[0])
            else:dev.set("Không thấy micro");info.configure(text="Cắm micro rồi mở lại cửa sổ này.")
        threading.Thread(target=lambda:self.q.put(("call",lambda n=REC.list_devices(self.ff()):found(n))),daemon=True).start()
        def tick():
            r=self.__dict__.get("_recorder")
            if r is None or not w.winfo_exists():return
            e=int(r.elapsed());clock.configure(text="%02d:%02d"%(e//60,e%60));w.after(250,tick)
        def start():
            r=self.__dict__.get("_recorder")
            if r is not None:return stop()
            d=dev.get()
            if d not in tuple(box.cget("values") or ()):info.configure(text="Chọn micro trước.");return
            dest=self._work_dir()/("ghiam_%d.wav"%int(time.time()*1000))
            try:self._recorder=REC.Recorder(self.ff(),d,dest).start()
            except Exception as e:info.configure(text=str(e)[:120]);self._recorder=None;return
            self._rec_at=self.t;rec_btn.configure(text="■ Dừng");info.configure(text="Đang ghi… bấm ■ Dừng khi xong.");tick()
        def stop():
            r=self.__dict__.get("_recorder")
            if r is None:return
            self._recorder=None;sec=r.stop();rec_btn.configure(text="● Ghi");clock.configure(text="00:00")
            if not r.dest.is_file() or r.dest.stat().st_size<2000:info.configure(text="Chưa ghi được tiếng.");return
            try:dur=float(core.probe(self.ff(),r.dest).get("dur") or sec)
            except Exception:dur=sec
            self.checkpoint();at=float(self.__dict__.get("_rec_at",self.t))
            self.p["audio"].append(dict(kind="audio",path=os.fspath(r.dest),start=at,end=at+dur,raw=dur,gain=1.,speed=1.,pitch=False,label="Ghi âm"))
            self.sel=("audio",len(self.p["audio"])-1);self.refresh();self._autosave_soon()
            info.configure(text="Đã chèn %.1f giây ghi âm ở vạch phát."%dur);self.message.set("Đã chèn ghi âm %.1f giây."%dur)
        rec_btn=T.Btn(row,"● Ghi",start,kind="primary",padx=16,pady=6,font=T.FONTB);rec_btn.pack(side="left",padx=4)
        T.Btn(row,"Đóng",w.destroy,kind="soft",padx=12,pady=6,font=FONTS).pack(side="left",padx=4)
        try:edit_ask.place_over_app(w,self)
        except Exception:pass
        return w
    def add_sfx(self,key):
        if self._export_lock():return
        import edit_sfx
        try:
            path=edit_sfx.path(key);dur=edit_sfx.seconds(key)
        except Exception as e:self.err(e);return
        name=dict((k,n) for k,n,_ in edit_sfx.SOUNDS)[key]
        self.checkpoint()
        self.p["audio"].append(dict(kind="audio",path=path,start=self.t,end=self.t+dur,raw=dur,gain=1.,speed=1.,pitch=False,role="sfx",label="Âm thanh · "+name))
        self.sel=("audio",len(self.p["audio"])-1);self.refresh();self.message.set("Đã chèn âm thanh «%s» ở vạch phát."%name)
    def translate_subs(self,both=False):
        """🌐 Dich phu de (kieu CapCut «Dịch»): dung nguon dich da cai trong trang Dịch phụ đề cua app. both=False: ban dich thay chu (Ctrl+Z lay lai);
        both=True (song ngu): giu chu goc, ban dich thanh hang thu hai. Da co hai hang thi ca hai nut deu dich lai tu chu goc vao hang dich."""
        if self._export_lock():return
        subs=[l for l in self.p["layers"] if core.is_sub_line(l) or l.get("kind")=="text"]
        if both:subs=[l for l in subs if core.is_sub_line(l)] or subs          # song ngu: chi phu de, chu tieu de them tay de yen
        if core.has_translations(subs):subs=[l for l in subs if not l.get("tl")];both=True
        subs=[l for l in subs if str(l.get("text","")).strip()]
        if not subs:self.message.set("Chưa có phụ đề để dịch.");return
        if self.__dict__.get("_translating"):self.message.set("Đang dịch…");return
        try:
            from subvoice import translate as tr, store
            cfg=store.load_config();prompts=store.load_prompts()
            prompt=next((it["text"] for it in prompts if it["name"]==cfg.get("prompt")),prompts[0]["text"] if prompts else "")
        except Exception as e:
            self.message.set("Chưa cài nguồn dịch: mở trang «Dịch phụ đề» chọn AI dịch trước. ("+str(e)[:80]+")");return
        rows=[dict(n=i+1,start=float(l.get("start",0)),end=float(l.get("end",0)),text=str(l["text"]),ts="",idx=str(i+1)) for i,l in enumerate(subs)]
        self._translating=True;self.message.set("Đang dịch %d dòng phụ đề…"%len(rows))
        import threading
        def work():
            try:
                cache=tr.Cache(rows,"edit-"+tr.provider_label(cfg),share=False)
                res=tr.translate(rows,prompt,cfg,cache,log=lambda *a:None,progress=lambda d,t:self.q.put(("call",lambda:self.message.set("Dịch %d/%d dòng"%(d,t)))))
                out={r["n"]:cache.text(r["n"]) for r in rows}
                self.q.put(("call",lambda:self._apply_translation(subs,out,res,both)))
            except Exception as e:
                self.q.put(("call",lambda e=e:self.message.set("Dịch chưa được: "+str(e)[:160])))
            finally:self._translating=False
        threading.Thread(target=work,daemon=True).start()
    def _apply_translation(self,subs,out,res,both=False):
        if self._export_lock():
            self.message.set("Đã dịch xong nhưng đang xuất video: dịch lại sau khi xuất xong.");return
        n=0;self.checkpoint();size=core.SIZES[self.p["size"]]
        for i,l in enumerate(subs,1):
            t=(out.get(i) or "").strip()
            if not t or not any(x is l for x in self.p["layers"]):continue
            if both:l["sub"]=True;core.set_translation(self.p["layers"],l,t,*size)
            else:l["text"]=t
            n+=1
        self.refresh();self._autosave_soon()
        miss=len(subs)-n
        self.message.set(("Phụ đề song ngữ: %d dòng" if both else "Đã dịch %d dòng phụ đề")%n+(f"; {miss} dòng chưa dịch giữ chữ cũ" if miss else "")+". Ctrl+Z để lấy lại.")
    def drop_sub_row(self,translation):
        """Phu de song ngu: xoa ca hang goc hoac ca hang ban dich (mot buoc Hoan tac)."""
        if self._export_lock():return
        keep,n=core.drop_sub_row(copy.deepcopy(self.p["layers"]),translation)
        if not n:self.message.set("Chưa có phụ đề song ngữ: bấm «Dịch song ngữ» trước.");return
        self.checkpoint();self.p["layers"]=keep;self.sel=None;self.refresh();self._autosave_soon()
        self.message.set("Đã xóa %d dòng ở hàng %s. Ctrl+Z để lấy lại."%(n,"bản dịch" if translation else "gốc"))
    def goto_start(self):
        """C: ve dau ban dung (vach phat ve 0, dang phat thi dung lai)."""
        if self.__dict__.get("play_start") is not None or self.__dict__.get("play_token") is not None:self.on_hide()
        self.t=0.;self.scale.set(0.);self.reveal_playhead();self.draw_timeline();self.draw()
    def keys_text(self):
        return edit_keys.help_text(self.__dict__.get("keys") or edit_keys.KeyMap(),self.jump_frames_now())
    def jump_frames_now(self):
        try:return max(1,min(self.JUMP_MAX,int(self.__dict__.get("jump_frames") or self.JUMP_FRAMES)))
        except (TypeError,ValueError):return self.JUMP_FRAMES
    @staticmethod
    def _prefs_file():
        import appinfo
        return Path(os.path.expanduser("~"))/appinfo.DATA_DIR/"edit_prefs.json"
    def _load_jump(self):
        """So khung Shift + mui ten nhay (nho giua cac lan mo app); loi doc -> mac dinh 10."""
        try:
            v=int(json.loads(self._prefs_file().read_text(encoding="utf-8")).get("jump_frames",self.JUMP_FRAMES))
            return max(1,min(self.JUMP_MAX,v))
        except Exception:return self.JUMP_FRAMES
    def set_jump_frames(self,n):
        self.jump_frames=max(1,min(self.JUMP_MAX,int(n)))
        try:self.keys_hint.configure(text=self.keys_text())
        except (AttributeError,tk.TclError):pass
        self._save_pref("jump_frames",self.jump_frames)
    def _load_pref(self,key,default=None):
        try:return json.loads(self._prefs_file().read_text(encoding="utf-8")).get(key,default)
        except Exception:return default
    def _save_pref(self,key,value):
        try:
            f=self._prefs_file();f.parent.mkdir(parents=True,exist_ok=True)
            try:d=json.loads(f.read_text(encoding="utf-8"))
            except Exception:d={}
            d[key]=value
            tmp=f.with_suffix(".tmp");tmp.write_text(json.dumps(d),encoding="utf-8");os.replace(tmp,f)
        except OSError:pass
    def step_playhead(self,direction,big=False):
        """← / →: dich vach phat lui (-1) / toi (+1) `jump_frames` khung (mac dinh 10 nhu CapCut); Shift (big) = nhich dung 1 khung. Giu phim thi chay lien tuc. Dang phat thi dung lai."""
        if self.__dict__.get("play_start") is not None or self.__dict__.get("play_token") is not None:self.on_hide()
        fps=max(1,int(self.p.get("fps",30) or 30))
        total=float(self.seek.cget("to"))
        n=round(self.t*fps)+direction*(1 if big else self.jump_frames_now())    # luon roi dung len luoi khung hinh
        self.t=core.clamp(n/fps,0,total);self.scale.set(self.t);self.reveal_playhead();self.draw_timeline();self.draw()
    def _queue_ime_sync(self,_event=None):
        if IME_AWARE:
            force=getattr(_event,"type",None)==tk.EventType.Activate
            self.after_idle(self._ime_sync,force)
    def _ime_sync(self,force=False):
        """Gõ tiếng Việt ở ô nhập; chỉ nhường phím tắt khi Edit có tiêu điểm."""
        if not IME_AWARE:return
        targets=()
        try:
            if self.winfo_viewable():
                w=self.focus_get()
                top=self.winfo_toplevel()
                if w is not None and w.winfo_toplevel() in (top,self.__dict__.get("own_win")) and not self._typing_in_field(w):
                    targets=tuple(dict.fromkeys((top,w))) if w.winfo_viewable() else (top,)
        except (tk.TclError,KeyError):pass   # popup or destroyed widget: restore text input
        old=self._ime_targets
        if not force and old==targets and self._ime_on==(not targets):return
        for w in old:
            if w not in targets:ime_enable(w,True)
        # Include the actual focused widget even when the edit mode didn't change.
        # Focus can move to a newly created widget or the outer Tk wrapper.
        results=[ime_enable(w,False) for w in targets]
        self._ime_ok=not results or all(results)
        self._ime_targets=targets
        self._ime_on=(not targets) if self._ime_ok else None
    def on_show(self):
        """Khôi phục tiêu điểm Edit ngay khi mở tab, ở cả cửa sổ thường."""
        self.after_idle(self._take_focus);self.after_idle(self._ime_sync)
    def _take_focus(self):
        try:
            if not self.winfo_viewable():return
            w=self.focus_get()
            if w is not None and w.winfo_viewable() and str(w).startswith(str(self)+"."):return
            self.timeline.focus_set()
        except (tk.TclError,KeyError):pass
    def _paint_snap(self):
        for key,b in self.snap_btns.items():
            b.configure(kind="flat_on" if getattr(self,"snap_"+key) else "flat")
    def _paint_tool(self):
        for name,b in (self.__dict__.get("tool_btns") or {}).items():
            b.configure(kind="flat_on" if name==self.__dict__.get("tool","select") else "flat")
    def set_tool(self,name):
        """A: chọn / kéo (mặc định). B: dao cắt — bấm vào đoạn nào trên timeline thì tách đoạn đó ngay chỗ bấm (như CapCut)."""
        self.tool=name;self._paint_tool()
        self.timeline.configure(cursor="crosshair" if name=="blade" else "")
        self.message.set("Dao cắt: bấm vào đoạn trên timeline để tách tại đó. Phím A để về chế độ chọn." if name=="blade" else "Chế độ chọn / kéo.")
    def marks(self):
        out=[]
        for v in self.p.get("marks") or ():
            try:out.append(float(v))
            except (TypeError,ValueError):pass
        return sorted(out)
    def beat_menu(self,widget):
        """Menu «Dò nhịp nhạc»: đặt mốc vào đúng nhịp để cắt / xếp cảnh theo nhạc (kiểu CapCut «Nhịp»)."""
        m=tk.Menu(self,tearoff=0,bg=PANEL2,fg=WHITE,activebackground=MINT,activeforeground="#0b0f14",font=FONT)
        for label,every in (("Đánh mốc mỗi nhịp",1),("Đánh mốc mỗi 2 nhịp",2),("Đánh mốc mỗi 4 nhịp",4)):
            m.add_command(label=label,command=lambda k=every:self.detect_beats(k))
        m.add_separator();m.add_command(label="Xóa mốc nhịp",command=self.clear_beats)
        try:m.tk_popup(widget.winfo_rootx(),widget.winfo_rooty()+widget.winfo_height())
        finally:m.grab_release()
        return m
    def beat_source(self):
        """Lớp âm thanh để dò nhịp: đang chọn > nhạc nền > âm thanh dài nhất không phải giọng đọc / tiếng động; không có thì None (dùng tiếng video)."""
        if self.sel and self.sel[0]=="audio" and 0<=self.sel[1]<len(self.p["audio"]):return self.p["audio"][self.sel[1]]
        music=[a for a in self.p["audio"] if a.get("role")=="music"] or [a for a in self.p["audio"] if a.get("role") not in ("voice","sfx")]
        return max(music,key=lambda a:float(a.get("end",0))-float(a.get("start",0))) if music else None
    def detect_beats(self,every=1):
        if self._export_lock():return
        if self.__dict__.get("_beating"):self.message.set("Đang dò nhịp…");return
        item=self.beat_source()
        if item is None and not self.p["clips"]:self.message.set("Thêm nhạc hoặc video có tiếng trước rồi dò nhịp.");return
        try:ff=self.ff()
        except Exception as e:return self.err(e)
        if item is not None:
            rate=core.voice_rate(item);start=float(item.get("start",0));length=max(0.,float(item.get("end",0))-start)
            job=("audio",str(item["path"]),core.voice_in(item),length*rate,start,rate)
            what=str(item.get("label") or Path(item["path"]).name)[:40]
        else:
            job=("clips",copy.deepcopy(self.p["clips"]));what="tiếng video"
        self._beating=True;self.message.set("Đang dò nhịp «%s»…"%what)
        project=self.p
        def work():
            try:
                if job[0]=="audio":
                    _,path,head,seconds,start,rate=job
                    times,bpm=edit_beats.beats(edit_beats.decode(ff,path,head,seconds))
                    times=[start+t/rate for t in times];bpm*=rate
                else:
                    import tempfile,edit_autosub
                    with tempfile.TemporaryDirectory(prefix="autostudio-beat-") as d:
                        wav=Path(d)/"a.wav";edit_autosub.timeline_audio(ff,job[1],wav)
                        times,bpm=edit_beats.beats(edit_beats.decode(ff,wav))
                res=(edit_beats.thin(times,every),bpm)
            except Exception as e:res=e
            self.q.put(("call",lambda:self._beats_done(project,res)))
        threading.Thread(target=work,daemon=True).start()
    def _beats_done(self,project,res):
        self._beating=False
        if project is not self.p or self._export_lock(say=False):return
        if isinstance(res,Exception):self.message.set("Chưa dò được nhịp: "+str(res)[:160]);return
        times,bpm=res
        if not times:self.message.set("Không thấy nhịp rõ trong đoạn âm thanh này.");return
        self.checkpoint()
        hand=self._manual_marks()
        new=sorted({round(float(t),3) for t in times if t>=0})
        self.p["beatmarks"]=new;self.p["marks"]=sorted(set(hand)|set(new))
        self.draw_timeline();self._autosave_soon()
        self.message.set("Đã đặt %d mốc nhịp (khoảng %d nhịp / phút). Kéo cảnh sẽ tự hút vào mốc; Ctrl+Z để bỏ."%(len(new),round(bpm)))
    def _manual_marks(self):
        """Mốc đánh tay (không kể mốc do dò nhịp)."""
        beat=self.p.get("beatmarks") or ()
        return [v for v in self.marks() if all(abs(v-b)>.002 for b in beat)]
    def clear_beats(self):
        if self._export_lock() or not self.p.get("beatmarks"):return
        self.checkpoint();keep=self._manual_marks();self.p.pop("beatmarks",None)
        if keep:self.p["marks"]=keep
        else:self.p.pop("marks",None)
        self.draw_timeline();self._autosave_soon();self.message.set("Đã xóa mốc nhịp; mốc đánh tay giữ nguyên.")
    def toggle_mark(self):
        """Đánh dấu mốc tại vạch phát (M); bấm lại đúng chỗ đó thì bỏ. Mốc hiện trên thước và được tính khi hút."""
        if self._export_lock():return
        near=max(.5/max(1,float(self.p.get("fps",30))),6/max(.01,self.__dict__.get("tscale",60.)))
        old=self.marks();keep=[v for v in old if abs(v-self.t)>near]
        self.checkpoint()
        if len(keep)==len(old):keep.append(round(float(self.t),3));self.message.set("Đã đánh dấu tại "+self._tcfmt(self.t))
        else:self.message.set("Đã bỏ dấu.")
        if keep:self.p["marks"]=sorted(keep)
        else:self.p.pop("marks",None)
        self.draw_timeline();self._autosave_soon()
    def _blade_at(self,e):
        """Dao cắt: tách đoạn / lớp dưới con trỏ đúng tại chỗ bấm."""
        top,bottom=getattr(self,"_track_bounds",(TLm.TRACK_TOP,float("inf")))
        for key,x,y,x2,y2,_ in reversed(self.tboxes):
            if x<=e.x<=x2 and y<=e.y<=y2 and top<=e.y<bottom and not self._locked(key,say=False):
                self._group_selection=frozenset();self.sel=key
                self.t=core.clamp(self.tleft+(e.x-TL_X)/self.tscale,0,float(self.seek.cget("to")));self.scale.set(self.t)
                self.cut_at_playhead("split");self.draw_timeline();return True
        return False
    def toggle_snap(self,key):
        """N: tự động gắn (hút vào vạch phát, mép lớp khác). P: hút vào đoạn chính (ranh giới các đoạn trên hàng Video, đầu / cuối video). Như CapCut."""
        if key=="main" and not self.snap_main and any(c.get("gap") for c in self.p["clips"]):
            if self._export_lock():return
            q=self.p["clips"]
            ids=[i for i,c in enumerate(q) if c.get("gap")]
            ripple=TLm.Ripple(TLm.video_delete_spans(q,ids))
            try:
                linked=ripple.tracks(self.p) if self.snap_link else {}
            except ValueError as exc:
                self.message.set(str(exc));return
            self.checkpoint()
            self.p["clips"]=[c for c in q if not c.get("gap")]
            self.p.update(linked);self.t=ripple.at(self.t)
            self.sel=None;self._group_selection=frozenset()
            self.refresh()
        setattr(self,"snap_"+key,not getattr(self,"snap_"+key));self._paint_snap()
        if key=="link":self.message.set("Liên kết: "+("BẬT — cắt/xóa ở hàng Video sẽ hút cả giọng, phụ đề và lớp phủ theo. Kiểu các dòng phụ đề vẫn chỉnh chung; chữ thêm tay vẫn chỉnh riêng." if self.snap_link else "TẮT — cắt/xóa chỉ đổi hàng được chọn; mỗi dòng phụ đề chỉnh riêng."))
        elif key=="main":self.message.set("Hút vào đoạn chính: "+("BẬT — cắt/xóa trên hàng Video sẽ khép khoảng trống." if self.snap_main else "TẮT — cắt/xóa giữ khoảng trống, có thể kéo clip tới chỗ trống."))
        else:self.message.set("Tự động gắn: "+("BẬT — kéo lớp gần vạch phát hoặc mép lớp khác thì hút vào." if self.snap_auto else "TẮT."))
    def reset_timeline(self):
        self.tzoom=1.;self.tleft=0.;self._sync_zoom();self.draw_timeline();self.timeline.focus_set()
    def overview_timeline(self):
        self.tzoom=MIN_TL_ZOOM;self.tleft=0.;self._sync_zoom();self.draw_timeline();self.timeline.focus_set()
    def _auto_zoom(self):
        """Ban dung dai co hang tram cau: mo ra la phong san de thay tung cau (~60 giay), thu nho bang thanh keo / phim X."""
        n=len(self.p["layers"])+len(self.p["audio"]);d=TLm.window_total(float(self.seek.cget("to")))
        if n>=120 and d>150:
            self.tzoom=core.clamp(d/60.,1,self._zmax());self.tleft=0.
        self._sync_zoom();self.draw_timeline()
    def scroll_tracks(self,direction):
        """Lan chuot tren timeline = cuon cac hang len / xuong (khi co hang bi khuat), khong troi ngang nhu keo thanh duoi."""
        before=int(self.__dict__.get("tvy",0))
        self.tvy=int(core.clamp(before+direction*TRACK_STEP,0,self.__dict__.get("_max_vy",0)))
        if self.tvy!=before:self._tv_hand=True;self.draw_timeline()
        return "break"
    def pan_timeline(self,fraction):
        d,span=self._t_window()
        self.tleft=core.clamp(self.tleft+span*fraction,0,max(0,d-span));self.draw_timeline()
        return "break"
    def reveal_playhead(self):
        d,span=self._t_window()
        if self.t<self.tleft or self.t>self.tleft+span:
            self.tleft=core.clamp(self.t-span*.33,0,max(0,d-span))
    def scrub(self,x):
        self.t=float(x);self.reveal_playhead();self.draw_timeline();self.draw()
    def toggle_play(self,event=None):
        """Xem co tieng: tron tieng (clip + giong + video chong) tu vach phat ra WAV tam roi phat cung luc voi cho chay hinh.
        Bam lan nua de dung. Khong co tieng nao thi chi chay hinh."""
        if self.play_start is not None or self.play_token is not None:
            self.on_hide();return "break"
        if not self.p["clips"]:return "break"
        if self.t>=core.length(self.p)-.05:self.t=0
        t0=self.t;token=self.play_token=threading.Event();self.play.set_icon("stop",tip="Dừng xem")
        p=copy.deepcopy(core.visible_project(self.p));self.play_proj=p          # ap dung an / tat tieng tung hang, giong luc xuat
        if not core.expected_audible(p):
            self.message.set("Đang xem hình (bản dựng chưa có tiếng nào).");self.q.put(("play_ready",(token,t0,None,None)));return "break"
        try:ff=self.ff()
        except Exception as e:
            self.q.put(("play_ready",(token,t0,None,e)));return "break"
        self.play_ff=ff
        self.message.set("Đang chuẩn bị tiếng xem thử…")
        def work():
            import tempfile
            fd,name=tempfile.mkstemp(prefix="autostudio_xem_",suffix=".wav");os.close(fd)
            try:
                end=core.mix_audio(ff,p,name,t0,PLAY_SPAN,token)
                self.q.put(("play_ready",(token,t0,name,None,end)))
            except Exception as e:
                try:os.unlink(name)
                except OSError:pass
                self.q.put(("play_ready",(token,t0,None,e)))
        threading.Thread(target=work,daemon=True).start()
        return "break"
    def _play_ready(self,token,t0,wav,error,end=None):
        if token is not self.play_token or token.is_set():
            if wav:
                try:os.unlink(wav)
                except OSError:pass
            return
        self.play_from=t0;self.play_start=time.monotonic();self._ctab=None;self._stream_off=False
        if wav:
            try:
                self._audio=self._start_audio(wav);self._audio_file=wav
                self.play_end=end;self.play_next=None;self.play_mixing=False
                self.message.set("Đang xem có tiếng. Bấm ■ để dừng; bấm vào thanh thời gian để nhảy tới chỗ bất kỳ.")
            except Exception as e:
                self.message.set("Xem hình, chưa phát được tiếng: "+str(e).splitlines()[0][:160])
        elif error is not None and not isinstance(error,InterruptedError):
            self.message.set("Xem hình, không có tiếng xem thử: "+str(error).splitlines()[0][:160])
    def _chain_audio(self):
        """Het doan tieng da tron thi phat tiep doan ke: tron truoc PLAY_AHEAD giay, den dung moc thi doi file."""
        end=getattr(self,"play_end",None)
        if end is None or end>=self._play_length()-.05:return
        nxt=getattr(self,"play_next",None)
        if nxt is None:
            if getattr(self,"play_mixing",False) or self.t<end-PLAY_AHEAD:return
            self.play_mixing=True;token=self.play_token;proj=self.play_proj;ff=self.play_ff
            def work():
                import tempfile
                fd,name=tempfile.mkstemp(prefix="autostudio_xem_",suffix=".wav");os.close(fd)
                try:
                    stop=core.mix_audio(ff,proj,name,end,PLAY_SPAN,token)
                    self.q.put(("play_next",(token,end,name,stop,None)))
                except Exception as e:
                    try:os.unlink(name)
                    except OSError:pass
                    self.q.put(("play_next",(token,end,None,None,e)))
            threading.Thread(target=work,daemon=True).start()
        elif self.t>=nxt[0]-.02:
            self.play_next=None
            begin,wav,stop=nxt
            if self.t-begin>1.5:                                  # tron cham hon du kien: bo, tron lai tu vach hien tai (hinh dung cho den khi co tieng)
                try:os.unlink(wav)
                except OSError:pass
                t=self.t;self.on_hide();self.t=t;self.toggle_play();return
            old=self._audio;oldfile=self._audio_file
            try:new=self._start_audio(wav)
            except Exception as e:
                try:os.unlink(wav)
                except OSError:pass
                self.play_end=None;self.message.set("Hết tiếng xem thử: "+str(e).splitlines()[0][:120]);return
            if old and old[0]=="proc":
                try:old[1].terminate()
                except Exception:pass
            self._audio=new;self._audio_file=wav;self.play_end=stop
            if oldfile:
                try:os.unlink(oldfile)
                except OSError:pass
    def _play_next_ready(self,token,begin,wav,stop,error):
        if token is not self.play_token or token.is_set():
            if wav:
                try:os.unlink(wav)
                except OSError:pass
            return
        self.play_mixing=False
        if wav:self.play_next=(begin,wav,stop)
        else:
            self.play_end=None
            if error is not None and not isinstance(error,InterruptedError):self.message.set("Hết tiếng xem thử: "+str(error).splitlines()[0][:140])
    def _start_audio(self,path):
        import subprocess,sys,shutil
        if os.name=="nt":
            import winsound
            winsound.PlaySound(path,winsound.SND_FILENAME|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
            return ("win",None)
        if sys.platform=="darwin":
            return ("proc",subprocess.Popen(["afplay",path],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
        player=shutil.which("ffplay")
        if not player:raise RuntimeError("Chưa có trình phát ffplay để phát tiếng.")
        return ("proc",subprocess.Popen([player,"-nodisp","-autoexit","-loglevel","quiet",path],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
    def _stop_audio(self):
        a=getattr(self,"_audio",None);self._audio=None
        if a:
            try:
                if a[0]=="win":
                    import winsound;winsound.PlaySound(None,winsound.SND_PURGE)
                elif a[1].poll() is None:
                    a[1].terminate()
                    try:a[1].wait(timeout=1)
                    except Exception:a[1].kill()
            except Exception:pass
        f=getattr(self,"_audio_file",None);self._audio_file=None
        if f:
            try:os.unlink(f)
            except OSError:pass
    def on_hide(self):
        picker=self.__dict__.get("font_picker")
        if picker is not None:picker.close()                                        # danh sach font dang mo thi dong lai khi roi trang / bat dau phat
        self.stop_preview()                                                         # dang nghe thu giong thi im
        try:
            if IME_AWARE and not self.winfo_viewable():self._ime_sync()                    # roi trang Edit: tra bo go cho cac trang khac
        except tk.TclError:pass
        if self.play_token is not None:self.play_token.set()
        self.play_token=None;self.play_start=None;self._stop_audio();self._stop_streams()
        nxt=getattr(self,"play_next",None)
        if nxt:
            try:os.unlink(nxt[1])
            except OSError:pass
        self.play_end=None;self.play_next=None;self.play_mixing=False
        self.play.set_icon("play",tip="Xem có tiếng · phím cách")
    def clock(self):
        if self.play_start is not None:
            total=self._play_length()
            self.t=min(self.play_from+time.monotonic()-self.play_start,total)
            self.scale.set(self.t);self.reveal_playhead();self.draw_playhead();self.draw()
            if self.t>=total:self.on_hide()
            else:self._chain_audio()
        while not self.q.empty():
            k,data=self.q.get_nowait()
            if k=="frame":
                self.busy_frame=False;key,pic,error=data
                if pic is not None:
                    self.frame_key=key;self.frame=pic
                    cache=self.__dict__.setdefault("_fcache",{});cache[key]=pic
                    while len(cache)>48:cache.pop(next(iter(cache)))
                else:
                    self.frame_key=key;self.frame=None
                    if error:self.message.set(error)
                self.draw()                                    # vach phat co the da sang cho khac trong luc giai ma: yeu cau khung cua cho hien tai
            elif k=="ocr_msg":
                token,msg=data
                if token is self.scan_token and not token.is_set():self.message.set(msg)
            elif k=="ocr_done":
                token,key,result=data
                if token is not self.scan_token:continue
                self.scan_token=None;self.scan_button.configure(text="Dò sub cứng")
                if token.is_set():
                    self.message.set("Đã dừng dò; bản dựng không đổi.")
                elif isinstance(result,Exception):
                    self.message.set("Không dò được sub.");self.err(result)
                elif key!=self._source_key():
                    self.message.set("Video/thứ tự/khung hình đã đổi trong lúc dò. Bấm dò lại.")
                elif not result:
                    self.message.set("Chưa nhận ra sub đổi câu ở vùng dưới. Có thể thêm vùng mờ bằng tay.")
                else:
                    self.suggestions=result;self.suggest_source=key
                    self.ocrbar.pack(fill="x",padx=9,pady=(0,2),before=self.dock)
                    self.t=(result[0]["start"]+result[0]["end"])/2;self.sel=None;self.refresh()
                    self.message.set(f"Đề xuất {len(result)} đoạn che mờ (viền vàng). Tua xem rồi bấm Áp dụng vùng mờ.")
            elif k=="voice_listened":
                self.voice_listening=False
                self.voice_listen.configure(state="normal")
                preset,error=data
                if error:self.message.set("Không phát được đoạn nghe thử: "+str(error).splitlines()[0])
                else:self.message.set("Đã nghe thử: "+preset+". Bộ lọc sẽ áp dụng khi xuất video.")
            elif k=="timeline":
                if not getattr(self,"_tl_wait",False):
                    self._tl_wait=True
                    self.after(150,self._tl_redraw)
            elif k=="status":
                if self.rendering:self._note_jobs(data)
                if not (self.rendering and time.time()<self._lock_until):self.message.set(data)      # vai giay dau sau khi bam nham thi giu cau «da khoa»
                if self.bar_t0 is not None:
                    pct=TLm.parse_pct(data)
                    if pct is not None:self._bar_set(pct)
                    else:self._bar_wait(data)
            elif k=="align_done":self._align_done(*data)
            elif k=="subs_done":self._subs_done(*data)
            elif k=="autocut_done":self._autocut_done(*data)
            elif k=="call":data()                                   # viec nen (✨ Tu dung...) goi lai tren luong giao dien
            elif k=="play_ready":self._play_ready(*data)
            elif k=="play_next":self._play_next_ready(*data)
            elif k=="finish":
                self.rendering=False;self.stop_btn.pack_forget();self._bar_hide();self._lock_ui()
                self.stop_btn.configure(state="normal",text="Dừng xuất")
                if isinstance(data,Exception):
                    self.message.set(str(data).splitlines()[0])
                    if not isinstance(data,InterruptedError):self.err(data)
                else:
                    target,enc,sec=data[:3];extra=data[3] if len(data)>3 else [];problems=data[4] if len(data)>4 else [];fell=data[5] if len(data)>5 else []
                    more=(" Kèm: "+", ".join(extra)+".") if extra else ""
                    how=self.jobs_text(enc,self._export_jobs)
                    gpu=self.fallback_text(fell)                                  # GPU phai bo giua chung: noi ro ly do (da ghi vao SmartCutData\edit_export_log.txt)
                    self.message.set(f"Đã lưu {Path(target).name} · {how} · {sec:.1f} giây.{more}"+("  ⚠ Có vấn đề, xem hộp thoại." if problems else "  ✓ Đã kiểm tra: đủ hình, đủ tiếng.")+(f"  ⚠ {gpu}" if gpu else ""))
                    notifysound.chime(self)                                          # tieng chuong bao xuat xong (khong bao gio loi; hop thoai ben duoi van hien nhu cu)
                    if problems:
                        messagebox.showwarning("Video xuất ra có vấn đề","Đã lưu "+Path(target).name+" nhưng kiểm tra thấy:\n\n• "+"\n• ".join(problems)+"\n\nBạn nên xuất lại hoặc kiểm tra nguồn trước khi dùng.",parent=self)
                    if messagebox.askyesno("Đã xuất video",f"Đã lưu video ({how}, {sec:.1f} giây).{more}"+(f"\n⚠ {gpu}" if gpu else "")+"\nMở video để xem?",parent=self):
                        try:self.open_file(target)
                        except Exception as e:self.err(e)
                    wd=workdir.find(self.src_path)
                    if wd is not None and not problems:                    # xuất ổn rồi: hỏi xóa luôn thư mục tạm (nặng hàng GB)
                        self._delete_folder(wd,self.p,keep=[target]+[os.path.splitext(target)[0]+e for e in ("_bia.jpg",".srt",".mp3")])
        self.after(33 if self.play_start is not None else 45,self.clock)
    def _bar_show(self,title):
        self.bar_t0=time.monotonic();self.bar_title.configure(text=title);self.bar_info.configure(text="Đang chuẩn bị…")
        self.bar_pb.stop();self.bar_pb.configure(mode="indeterminate");self.bar_pb["value"]=0;self.bar_pb.start(14)
        if not self.bar.winfo_ismapped():self.bar.pack(side="bottom",fill="x",padx=10,pady=(2,2),before=self.dock)
    def _bar_wait(self,text=""):
        """Buoc chua biet % (doi may, kiem tra tep…): thanh chay qua lai, tinh lai thoi gian con lai tu dau."""
        if self.bar_t0 is None:return
        self.bar_t0=time.monotonic();self.bar_info.configure(text=text[:40])
        self.bar_pb.stop();self.bar_pb.configure(mode="indeterminate");self.bar_pb.start(14)
    def _bar_set(self,pct):
        if self.bar_t0 is None:return
        if str(self.bar_pb.cget("mode"))!="determinate":self.bar_pb.stop();self.bar_pb.configure(mode="determinate")
        self.bar_pb["value"]=pct
        eta=TLm.eta_text(time.monotonic()-self.bar_t0,pct)
        self.bar_info.configure(text="%d%%"%pct+("  ·  "+eta if eta else ""))
    def _bar_hide(self):
        self.bar_t0=None;self.bar_pb.stop();self.bar.pack_forget()
    def _clip_table(self):
        """(thoi diem dau tung clip, tong do dai clip, do dai ca ban dung). Khi phat thi nho lai: moi nhip dong ho khong phai cong lai hang chuc nghin clip
        (ban dung 11 gio sau Tu can co ~10 nghin clip: cong lai ~5 ms moi lan). Sua ban dung (refresh) / dung phat thi bo bang nho."""
        q=self.p["clips"];tab=self._ctab
        if tab is not None and self.play_start is not None and tab[0] is q and tab[1]==len(q) and tab[5] is self.p["audio"] and tab[6]==len(self.p["audio"]):
            return tab[2],tab[3],tab[4]
        starts=[];pos=0.
        for c in q:
            starts.append(pos);pos+=core.amount(c)
        total=max(pos,*([float(m["end"]) for m in self.p["audio"]] or [0]))
        if self.play_start is not None:self._ctab=(q,len(q),starts,pos,total,self.p["audio"],len(self.p["audio"]))
        return starts,pos,total
    def _play_length(self):
        return self._clip_table()[2]
    def _stop_streams(self):
        pl=getattr(self,"_streams",None);self._streams=None;self._ctab=None;self._stream_last=None
        if pl is not None:pl.stop()
    def _stream_frame(self,i,starts,w,h,flip):
        """Dang phat: lay khung tu luong ffmpeg doc lien tuc (edit_stream) thay vi goi ffmpeg rieng cho tung khung. True = da xu ly (giu hinh cu neu
        luong chua ra khung); False = khong dung duoc luong (ffmpeg loi / tep khong doc duoc) -> goi cach cu."""
        q=self.p["clips"];c=q[i];sp=core.clip_speed(c);t=self.t
        try:
            pl=self._streams
            if pl is None:self._streams=pl=edit_stream.StreamPlayer(self.ff())
            pos=c["in"]+max(0.,t-starts[i])*sp
            src,spos=self._stab_source(c,pos)
            now=(src,spos,max(.05,float(c["out"])-pos),sp,flip,starts[i])
            after=None
            if i+1<len(q) and starts[i+1]-t<=edit_stream.LEAD:
                n=q[i+1]
                if not n.get("gap") and Path(n["path"]).suffix.lower() not in core.PICTURE:
                    src,spos=self._stab_source(n,float(n.get("in",0)))
                    after=(src,spos,core.src_amount(n),core.clip_speed(n),str(n.get("flip") or ""),starts[i+1])
            res=pl.frame(t,w,h,now,after)
        except Exception:
            self._stop_streams();self._stream_off=True;return False
        if res=="failed":
            self._stop_streams();self._stream_off=True;return False
        if res is not None:
            idx,buf=res;mark=(id(pl.cur),idx)
            if mark!=getattr(self,"_stream_last",None):
                self._stream_last=mark
                self.frame=Image.frombuffer("RGB",(w,h),buf,"raw","RGB",0,1);self.frame_key=("stream",idx)
        return True
    def _stab_source(self,c,pos):
        """(tep khung xem doc, vi tri trong tep do) cho giay `pos` cua tep goc. Clip bat chong rung: dung ban xem da chong rung (chua co thi tao ngam)."""
        if not c.get("stab") or c.get("gap"):return c["path"],pos
        proxies=self.__dict__.get("_stab")
        if proxies is None:proxies=self._stab=edit_stab.Proxies()
        try:
            ff=self.ff()
            hit=proxies.get(ff,c["path"],float(c.get("in",0)),float(c.get("out",pos)),lambda p:core.probe(ff,p).get("size"),
                            lambda error:self.q.put(("call",lambda:self._stab_done(error))))
        except (OSError,ValueError,RuntimeError):
            return c["path"],pos
        if hit:return hit[0],max(0.,pos-hit[1])
        if proxies.busy:self.message.set("Đang tạo bản xem chống rung (khung xem tạm hiện hình gốc)…")
        return c["path"],pos
    def _stab_done(self,error):
        if error:self.message.set("Chưa tạo được bản xem chống rung: %s (bản xuất vẫn chống rung)."%str(error)[:120]);return
        self.message.set("Đã chống rung: khung xem đang hiện bản đã ổn định.")
        self.frame_key=None
        if self.play_start is None:self.draw()
    def _picture_rect(self,c):
        """(x, y, rong, cao) cua hinh video nam trong khung xem `c`."""
        w,h=core.SIZES[self.p["size"]];k=min(max(20,c.winfo_width()-12)/w,max(20,c.winfo_height()-12)/h)
        vw=max(2,int(w*k));vh=max(2,int(h*k))
        return (c.winfo_width()-vw)//2,(c.winfo_height()-vh)//2,vw,vh
    def geom(self):
        c=self.preview
        if c is self.__dict__.get("own_canvas"):return 0,0,max(2,c.winfo_width()),max(2,c.winfo_height())      # cua so rieng: hinh phu kin, khong vien den
        return Page._picture_rect(self,c)
    @staticmethod
    def _flip_image(im,flip):
        if "h" in flip:im=ImageOps.mirror(im)
        if "v" in flip:im=ImageOps.flip(im)
        return im
    def frame_request(self,w,h):
        if not self.p["clips"]:self.frame=None;return
        q=self.p["clips"];starts,_,_=self._clip_table()
        i=max(0,bisect.bisect_right(starts,self.t)-1);c=q[i];dt=self.t-starts[i]
        if dt>=core.amount(c):dt=max(0,core.amount(c)-.05)      # vach phat o cuoi / sau het: khung gan cuoi cua clip cuoi
        if c.get("gap"):
            self.frame=None;self.frame_key=None
            return
        video=Path(c["path"]).suffix.lower() not in core.PICTURE
        pos=max(0,c["in"]+dt*core.clip_speed(c))             # toc do clip: giay tren timeline -> giay trong tep nguon
        flip=str(c.get("flip") or "")
        if self.play_start is not None and video and not self._stream_off and self._stream_frame(i,starts,w,h,flip):return
        src,spos=self._stab_source(c,pos) if video else (c["path"],pos)                    # clip bat chong rung: doc ban xem da chong rung
        key=(src,int(spos*8)/8 if video else 0,w,h)+((flip,) if flip else ())              # khung da lat co khoa rieng (khong lan voi khung chua lat)
        cache=self.__dict__.setdefault("_fcache",{})
        hit=cache.get(key)
        if hit is not None:                                   # da giai ma khung nay roi (quay lai cho cu): hien ngay, khong goi ffmpeg
            cache[key]=cache.pop(key);self.frame=hit;self.frame_key=key;return
        if key==self.frame_key:return
        if video:                                              # chua co khung that: hien tam hinh thu nho gan nhat da co (nhu CapCut hien ban nhap truoc) de khung xem khong dung nguyen hinh cu
            store=getattr(self,"_tlstore",None)
            ph=store.peek(c["path"],int(pos*8)/8) if store is not None else None
            if ph is not None:self.frame=self._flip_image(ph,flip)
        if self.busy_frame:return                              # dang giai ma khung truoc: xong se tu yeu cau khung moi nhat (xem clock)
        self.busy_frame=True
        def work():
            try:
                if video:
                    import lowmem
                    src=lowmem.preview_path(self.ff(),key[0])                         # may nhe + video 2K / 4K: doc ban xem nhe 540p (ban xuat van dung tep goc)
                    p=core.shell(self.ff(),["-v","error","-ss",str(key[1]),"-i",src,"-an","-sn","-dn","-vf",("hflip," if "h" in flip else "")+("vflip," if "v" in flip else "")+f"scale={w}:{h}:force_original_aspect_ratio=decrease","-frames:v","1","-q:v","4","-c:v","mjpeg","-f","image2pipe","-"],timeout=7)
                    if not p.stdout:raise ValueError("Không đọc được khung video: "+Path(key[0]).name)
                    im=Image.open(io.BytesIO(p.stdout)).convert("RGB")
                else:
                    import lowmem
                    with lowmem.open_still(key[0],(w,h)) as i:im=self._flip_image(ImageOps.exif_transpose(i).convert("RGB"),flip)       # may nhe: anh 8K / 16K giai ma nho
                self.q.put(("frame",(key,ImageOps.contain(im,(w,h)),None)))
            except Exception as e:self.q.put(("frame",(key,None,str(e))))
        threading.Thread(target=work,daemon=True).start()
    def show_original(self,on):
        """Giu nut «Xem gốc»: khung xem hien khung hinh goc cua clip (khong mau, hieu ung, khung hinh, chu); tha ra ve binh thuong."""
        self._show_orig=bool(on);self.draw(request=False)
    def draw(self,request=True):
        if self.__dict__.get("drag") is None:
            try:self._kf_follow()
            except Exception:pass
        c=self.preview; x,y,w,h=self.geom()
        if request:self.frame_request(w,h)
        c.delete("all")
        if self.__dict__.get("_show_orig"):
            im=Image.new("RGB",(w,h),"black")
            if self.frame is not None:
                a=ImageOps.contain(self.frame,(w,h));im.paste(a,((w-a.width)//2,(h-a.height)//2))
            self.photo=ImageTk.PhotoImage(im);c.create_image(x,y,image=self.photo,anchor="nw")
            c.create_text(x+10,y+10,text="GỐC",anchor="nw",fill="#ffffff",font=(UI,10,"bold"))
            return
        im=Image.new("RGB",(w,h),"black");boxes=[]
        hidden={k for k,r in (("image",1),("video",1),("blur",2),("text",3)) if core.lane_flag(self.p,r,"hide")}      # hang bi an (👁 dau hang): khong ve trong khung xem
        if self.frame is not None and not core.lane_flag(self.p,0,"hide"):
            cur=self._clip_at_playhead()
            src=self.frame
            if cur is not None:
                try:src=core.crop_image(src,cur)                          # cat khung (crop) truoc moi buoc khac, nhu luc xuat
                except Exception:pass
            if cur is not None and not edit_adjust.is_default(cur):          # xoay / mau / mo dan: cung cong thuc voi luc xuat (edit_adjust)
                starts,_,_=self._clip_table();k=max(0,bisect.bisect_right(starts,self.t)-1)
                try:src=edit_adjust.preview(src,cur,self.t-starts[k],core.amount(cur))
                except Exception:src=self.frame
            a=ImageOps.contain(src,(w,h));at=((w-a.width)//2,(h-a.height)//2)
            curx=cur
            if cur is not None and edit_keyframes.has(cur):             # khung hinh chinh: zoom / vi tri tai vach phat (cung cong thuc voi xuat)
                starts,_,_=self._clip_table();k=max(0,bisect.bisect_right(starts,self.t)-1)
                curx=edit_keyframes.apply_clip(cur,self.t-starts[k])
            if curx is not None and (core.has_xform(curx) or edit_keyframes.has(curx)):                # hinh bi keo / co gian: cung cong thuc voi luc xuat (edit_render.xform_filter)
                z=core.clip_zoom(curx);ox,oy=core.clip_shift(curx)
                sw,sh=max(2,round(a.width*z)),max(2,round(a.height*z))
                a=a.resize((sw,sh),Image.BILINEAR);at=(round((w-sw)/2+ox*w),round((h-sh)/2+oy*h))
            if cur is not None and core.blur_bg(cur):                  # Tu dung: nguyen hinh tren nen mo (cung cach voi luc xuat)
                im=ImageEnhance.Brightness(ImageOps.fit(src,(w,h)).filter(ImageFilter.BoxBlur(max(2,min(w,h)/24)))).enhance(.88)
            im.paste(a,at)
            if cur is not None and (core.has_motion(cur) or core.trans_of(cur)):      # Tu dung: phong cham / giat zoom / lia ngang / chop, cung cong thuc voi luc xuat
                starts,_,_=self._clip_table();k=max(0,bisect.bisect_right(starts,self.t)-1)
                dt=self.t-starts[k];whole=core.amount(cur)
                fz=core.motion_factor(cur,dt,whole) if core.has_motion(cur) else 1.
                if fz>1.001:
                    px,py=core.clip_focus(cur,core.clamp(dt/max(.05,whole),0,1))
                    sw,sh=max(w,round(w*fz)),max(h,round(h*fz));x0,y0=round((sw-w)*px),round((sh-h)*py)
                    im=im.resize((sw,sh),Image.BILINEAR).crop((x0,y0,x0+w,y0+h))
                col,al=core.trans_alpha(cur,dt)
                if al>.01:im=Image.blend(im,Image.new("RGB",(w,h),col),al)
            if cur is not None and (edit_vfx.active(cur) or edit_vfx.trans_of(cur) or edit_vfx.out_clip(cur)):     # hieu ung dong + chuyen canh vao / hoat anh ra: cung cong thuc voi luc xuat (edit_vfx)
                starts,_,_=self._clip_table();k=max(0,bisect.bisect_right(starts,self.t)-1);dt=self.t-starts[k]
                try:
                    im=edit_vfx.preview(im,cur,dt)
                    im=edit_vfx.trans_preview(im,cur,dt)
                    im=edit_vfx.trans_out_preview(im,cur,dt,core.amount(cur))
                except Exception:pass
            if cur is not None and (cur.get("sm") or cur.get("enh") or cur.get("skw") or cur.get("skr")):
                try:im=core.skin_preview(core.smooth_preview(im,cur),cur)
                except Exception:pass
            if cur is not None and edit_mask.get(cur):                   # mat na clip: ngoai mat na la den (nhu ban xuat)
                try:im=edit_mask.apply(im,edit_mask.get(cur),black=True)
                except Exception:pass
        if not self.p["clips"]:
            c.create_text(x+w/2,y+h/2,text="Thêm video để bắt đầu",fill=MUTED,font=(UI,14))
            if not self.p["layers"]:return
        show=lambda j,o:o["start"]<=self.t<o["end"] or (self.sel==("layers",j) and o["kind"]!="text")      # chu dang chon ma vach phat nam ngoai thoi gian cua no thi KHONG ve (khong de len cau sub dang chay, nhu CapCut)
        def put_layer(dst,pic,pos,l):             # lop co che do hoa tron: tron voi hinh video phia duoi (cung cong thuc voi ban xuat)
            mode=edit_blend.get(l);turn=core.layer_turn(l)
            if abs(turn)>.05:                     # xoay quanh tam hop (rotate cua ban xuat quay theo chieu kim)
                cx,cy=pos[0]+pic.width/2,pos[1]+pic.height/2
                pic=pic.rotate(-turn,resample=Image.BICUBIC,expand=True);pos=(round(cx-pic.width/2),round(cy-pic.height/2))
            if mode:edit_blend.paste(dst,pic,pos,mode,base=im)
            else:dst.paste(pic,pos,pic)
        def paint(dst,j,l):                       # mot lop anh / video chong / che mo / hinh ve len anh dst (khung xem; lop «trên phụ đề» ve len lop phu rieng)
            l=edit_keyframes.apply_layer(l,self.t-float(l.get("start",0)))      # khung hinh chinh: vi tri / kich thuoc tai vach phat
            a,b,ww,hh=core.rect(l,w,h,l["kind"]=="blur")
            if l["kind"]=="blur":
                patch=dst.crop((a,b,a+ww,b+hh)).filter(ImageFilter.BoxBlur(max(2,l.get("strength",16)*w/core.SIZES[self.p["size"]][0])))
                dst.paste(patch,(a,b))
            elif l["kind"]=="video":                      # video chong: khung hinh tai vach phat (nap ngam, hien dan)
                store=self._tl_store()
                fr=store.thumb(l["path"],l.get("in",0)+max(0.,self.t-l["start"]),height=max(48,hh)) if store else None
                pic=ImageOps.contain((fr or Image.new("RGB",(ww,hh),(22,28,48))).convert("RGBA"),(ww,hh))
                if l.get("ck"):
                    try:pic=core.chroma_key(pic,l)              # xoa nen mau: cung cong thuc gan dung voi chromakey luc xuat
                    except Exception:pass
                if l.get("bgmask") and store and fr is not None:        # xoa nen nguoi: khung mat na cung giay lam kenh trong suot (giong alphamerge luc xuat)
                    try:
                        mk=store.thumb(l["bgmask"],max(0.,float(l.get("in",0))-float(l.get("bgmask_in",0)))+max(0.,self.t-l["start"]),height=max(48,hh))
                        if mk is not None:
                            al=mk.convert("L").resize(pic.size);pic.putalpha(ImageChops.multiply(pic.getchannel("A"),al))
                    except Exception:pass
                if edit_mask.get(l):
                    try:pic.putalpha(ImageChops.multiply(pic.getchannel("A"),edit_mask.image(ww,hh,edit_mask.get(l)).resize(pic.size)))
                    except Exception:pass
                op=core.opacity(l)
                if op<1:pic.putalpha(pic.getchannel("A").point(lambda v,op=op:int(v*op)))
                put_layer(dst,pic,(a+(ww-pic.width)//2,b+(hh-pic.height)//2),l)
            elif l.get("shape"):                           # hinh ve 2D: ve lai dung kich thuoc hop (cung cong thuc voi luc xuat), net khong bi meo khi co giac
                try:
                    pic=edit_shapes.render_cached(l["shape"],ww,hh,h).copy()
                    op=core.opacity(l)
                    if op<1:pic.putalpha(pic.getchannel("A").point(lambda v,op=op:int(v*op)))
                    put_layer(dst,pic,(a,b),l)
                except ValueError:pass
            else:
                try:
                    with lowmem.open_still(l["path"],(ww,hh)) as img:
                        if getattr(img,"is_animated",False) and Path(l["path"]).name.startswith("motion_") and Path(l["path"]).suffix.lower()==".apng":
                            from edit_sticker_motion import frame_index
                            img.seek(frame_index(l["path"],self.t-l["start"]))
                        p=ImageOps.contain(img.convert("RGBA"),(ww,hh))
                        if edit_mask.get(l):p=edit_mask.apply(p,edit_mask.get(l))          # mat na: cung anh mat na voi ban xuat
                        op=core.opacity(l)
                        if op<1:p.putalpha(p.getchannel("A").point(lambda v,op=op:int(v*op)))
                        put_layer(dst,p,(a+(ww-p.width)//2,b+(hh-p.height)//2),l)
                except (OSError,ValueError):pass
            boxes.append((j,(x+a,y+b,x+a+ww,y+b+hh)))
        for j,l in enumerate(self.p["layers"]):
            if l["kind"]=="text" or l["kind"] in hidden or not show(j,l):continue
            if l.get("top") and l["kind"] in ("image","video"):continue      # nam tren phu de: ve sau chu (giong thu tu ban xuat)
            paint(im,j,l)
        self.photo=ImageTk.PhotoImage(im);c.create_image(x,y,image=self.photo,anchor="nw")
        if not self.p["clips"]:c.create_text(x+w/2,y+22,text="Thêm video để xuất MP4",fill=MUTED)
        self.caption_photos=[]
        for j,layer in enumerate(self.p["layers"]):
            if layer["kind"]!="text" or "text" in hidden or not show(j,layer):continue
            layer=edit_keyframes.apply_layer(layer,self.t-float(layer.get("start",0)))       # khung hinh chinh cua chu: vi tri / co chu tai vach phat
            xx=x+layer["x"]*w;yy=y+layer["y"]*h;size=max(9,round(h*layer["size"]))
            pw,ph=core.SIZES[self.p["size"]]
            rel=self.t-float(layer.get("start",0))
            if layer.get("anim_loop") in core.MARQUEE:                 # chu chay ngang / doc: cung cong thuc voi ban xuat (marquee_xy)
                ex=round(core.clamp(layer.get("size",.048),.01,.32)*ph)
                (x0,y0),(x1,y1)=core.marquee_xy(layer,layer["x"]*pw,layer["y"]*ph,pw,ph,ex,layer["anim_loop"])
                u=core.clamp(rel/max(.1,float(layer.get("end",1))-float(layer.get("start",0))),0,1);xx=x+(x0+(x1-x0)*u)/pw*w;yy=y+(y0+(y1-y0)*u)/ph*h
            caption=core.wrapped_text(layer,pw,ph)
            ww=core.wrap_width(layer)
            def bounds(bb):
                return (xx-ww*w/2,bb[1],xx+ww*w/2,bb[3]) if ww is not None else bb
            fg,outline,bg,shadow=core.palette_of(layer);X=core.txs(layer)
            token=layer.get("font_file") or edit_fonts.font_token(layer["font"],core.bundled_fonts())
            custom_box=core.custom_bg(layer)
            custom_stroke="outline_1080" in layer
            if token:
                try:                                                    # ve dung nhu libass luc xuat (edit_textdraw): khung xem bang video
                    ImageFont.truetype(str(core.resolve_font(token)),12)
                    tile=edit_textdraw.render(layer if layer.get("font_file") else dict(layer,font_file=str(token)),caption,w,h,self.t)
                    if tile is None:continue
                    op=core.opacity(layer)
                    if op<1:tile.putalpha(tile.getchannel("A").point(lambda v,op=op:int(v*op)))
                    if X.get("rot"):tile=tile.rotate(-float(X["rot"]),resample=Image.BICUBIC,expand=True)      # xoay chu (giong \frz luc xuat)
                    pic=ImageTk.PhotoImage(tile);self.caption_photos.append(pic)
                    item=c.create_image(xx,yy,image=pic)
                    bb=c.bbox(item)
                    if bb:boxes.append((j,bounds(bb)))
                    continue
                except (OSError,ValueError):
                    pass
            args=dict(text=caption,font=(layer["font"],-size),justify="center")
            op=core.opacity(layer)
            if op<1:   # Tk khong co do trong suot: tron mau chu voi mau hinh nen phia sau (xem truoc gan dung; xuat MP4 dung do mo that)
                try:
                    px=im.crop((int(xx-x-size*2),int(yy-y-size),int(xx-x+size*2),int(yy-y+size))).resize((1,1)).getpixel((0,0))
                    under="#%02x%02x%02x"%tuple(px[:3])
                except (ValueError,OSError):under="#000000"
                mixc=lambda c:T.mix(under,c if str(c).startswith("#") and len(str(c))==7 else "#ffffff",op)
                fg=mixc(fg);outline=mixc(outline) if outline else outline;bg=mixc(bg) if bg else bg
                shadow_fill=T.mix(under,"#000000",op)
            else:shadow_fill="black"
            if shadow:c.create_text(xx+3,yy+3,fill=shadow_fill,**args)
            step=2
            if custom_stroke:
                outline,px=core.caption_outline(layer,h)
                step=max(1,round(px)) if px else 0
            if outline and step:
                for dx,dy in ((-step,0),(step,0),(0,-step),(0,step)):c.create_text(xx+dx,yy+dy,fill=outline,**args)
            item=c.create_text(xx,yy,fill=fg,**args)
            bb=c.bbox(item)
            if bb:
                if bg:
                    if custom_box:
                        fixed=core.backdrop_width(layer)
                        pad=round(w*core.backdrop_padding(layer))+max(5,round(size*.275))
                        a,b=(xx-w*fixed/2,xx+w*fixed/2) if fixed is not None else (bb[0]-pad,bb[2]+pad)
                        top,bottom=bb[1]-2,bb[3]+2
                        background=T.rrect(c,a,top,b,bottom,core.box_radius(b-a,bottom-top,core.bg_round(layer)),fill=bg,outline="")
                    else:
                        background=c.create_rectangle(bb[0]-5,bb[1]-2,bb[2]+5,bb[3]+2,fill=bg,outline="")
                    c.tag_lower(background,item)
                boxes.append((j,bounds(bb)))
        tops=[(j,l) for j,l in enumerate(self.p["layers"]) if l.get("top") and l["kind"] in ("image","video") and l["kind"] not in hidden and show(j,l)]
        if tops:                                                       # anh / video «trên phụ đề»: lop phu trong suot ve sau chu, khop 1:1 voi ban xuat
            ov=Image.new("RGBA",(w,h),(0,0,0,0))
            for j,l in tops:paint(ov,j,l)
            self.top_photo=ImageTk.PhotoImage(ov);c.create_image(x,y,image=self.top_photo,anchor="nw")
        for rx0,ry0,rx1,ry1 in ((-9,-9,x+w+4000,y),(-9,y+h,x+w+4000,y+h+4000),(-9,y,x,y+h),(x+w,y,x+w+4000,y+h)):      # chu keo ra ngoai khung bi cat o mep khung (xuat video cung cat), khung chon ben duoi van ve het
            c.create_rectangle(rx0,ry0,rx1,ry1,fill=INPUT,outline="")
        self.boxes=boxes
        geo=self._clip_geo=self._xform_geo(x,y,w,h)
        if geo:                                                        # khung chon quanh hinh + nut tron 4 goc (keo goc = co gian quanh tam, keo trong hinh = di chuyen)
            a,b,d,e=geo["box"];c.create_rectangle(a,b,d,e,outline="#ffffff",width=1)
            for hx,hy in ((a,b),(d,b),(a,e),(d,e)):c.create_oval(hx-6,hy-6,hx+6,hy+6,fill="#ffffff",outline="#1b1f2b",width=1)
        for o in self.suggestions:
            if o["start"]<=self.t<o["end"]:
                a,b,ww,hh=core.rect(o,w,h)
                c.create_rectangle(x+a,y+b,x+a+ww,y+b+hh,outline=T.ORANGE,width=2,dash=(5,4))
        self._del_btn=self._rot_btn=None
        for j,bb in boxes:
            if self.sel==("layers",j):
                a,b,d,e=bb;c.create_rectangle(a,b,d,e,outline="#ffffff",width=1)             # khung trang mong + nut tron o 4 goc nhu CapCut (keo goc de doi co chu / kich thuoc quanh tam)
                if not self.rendering:                                    # ✕ xoa lop (goc tren trai, ra ngoai khung) + ⟳ xoay chu (duoi giua) nhu CapCut
                    dx_,dy_=a-14,b-14;c.create_oval(dx_-8,dy_-8,dx_+8,dy_+8,fill="#2a2f3d",outline="#ffffff",width=1)
                    c.create_text(dx_,dy_,text="✕",fill="#ffffff",font=(UI,8,"bold"));self._del_btn=(dx_,dy_,j)
                    if self.p["layers"][j]["kind"]=="text":
                        rx_,ry_=(a+d)/2,e+18;c.create_oval(rx_-8,ry_-8,rx_+8,ry_+8,fill="#2a2f3d",outline="#ffffff",width=1)
                        c.create_text(rx_,ry_,text="⟳",fill="#ffffff",font=(UI,9,"bold"));self._rot_btn=(rx_,ry_,j,((a+d)/2,(b+e)/2))
                for hx,hy in ((a,b),(d,b),(a,e),(d,e)):c.create_oval(hx-6,hy-6,hx+6,hy+6,fill="#ffffff",outline="#1b1f2b",width=1)
                if self.p["layers"][j]["kind"]=="text":
                    mid=(b+e)/2
                    for hx in (a,d):
                        c.create_rectangle(hx-2,mid-7,hx+2,mid+7,fill="#ffffff",outline="#1b1f2b")
        gx,gy=(self.__dict__.get("_guides") or (False,False)) if self.drag else (False,False)
        if gx:c.create_line(x+w/2,y,x+w/2,y+h,fill=T.GUIDE,width=1)       # vach can giua (nhu CapCut) khi hop dang keo da hut vao giua khung
        if gy:c.create_line(x,y+h/2,x+w,y+h/2,fill=T.GUIDE,width=1)
    def _tl_store(self):
        """Kho hinh thu nho / song am cua timeline (nap bang luong nen). Chua co ffmpeg thi tra None va ve thanh phang nhu truoc."""
        if getattr(self,"_tlstore",None) is None:
            f=tools.find_ffmpeg(app_dir=getattr(self.app,"APP_DIR",None))
            if not f:return None
            import edit_timeline
            self._tlstore=edit_timeline.Store(f,lambda:self.q.put(("timeline",None)))
        return self._tlstore
    def _tl_redraw(self):
        self._tl_wait=False
        try:
            self.draw_timeline()
            if any(l["kind"]=="video" for l in self.p["layers"]):self.draw(request=False)
        except tk.TclError:pass
        try:
            if self.__dict__.get("_cat","media")=="media":self.draw_media_grid()        # hinh thu nho vua nap xong: ve lai luoi thu vien
        except Exception:pass
    def draw_timeline(self):
        q=self.timeline; q.delete("all");self._tl_photos=[]
        kho=self.__dict__.get("_tlstore")
        if hasattr(kho,"new_view"):kho.new_view()                     # viec nap hinh cua khung nhin cu bo di: doan dang thay duoc nap truoc
        total,span=self._t_window()
        Wd=max(q.winfo_width(),200)
        width=max(50,Wd-TL_X-10)
        hb=TLm.hbar_geometry(total,span,self.tleft,width);bar_h=TLm.HBAR_H if hb else 0     # phong to thi co thanh cuon ngang o day (keo de lia), thu nho het thi thoi
        H=max(q.winfo_height(),120)
        _,audio_rows=TLm.stack_rows([(o["start"],o["end"]) for o in self.p["audio"]],TLm.MAX_ROWS)
        _,image_rows=TLm.stack_rows([(o["start"],o["end"]) for o in self.p["layers"] if o["kind"] in ("image","video")],TLm.MAX_ROWS)
        _,blur_rows=TLm.stack_rows([(o["start"],o["end"]) for o in self.p["layers"] if o["kind"]=="blur"],TLm.MAX_ROWS)
        _,text_rows=TLm.stack_rows([(o["start"],o["end"]) for o in self.p["layers"] if o["kind"]=="text"],TLm.MAX_ROWS)
        RU=self.__dict__.get("_ruler_px",TLm.RULER)
        track_top=RU+TLm.RULER_GAP
        lay=TLm.lane_layout(H-bar_h,audio_rows,image_rows,blur_rows,text_rows,ruler=RU)
        self._max_vy=max(0,lay[-1][0]+lay[-1][1]+TLm.TRACK_BOTTOM_GAP-(H-bar_h))             # hang nhieu qua khung timeline: lan chuot cuon cac hang len / xuong nhu CapCut
        if H!=self.__dict__.get("_tv_h"):self._tv_h=H;self._tv_hand=False        # vua keo khung cao / thap: lai giu hang Video trong tam nhin
        if not self.__dict__.get("_tv_hand"):self.tvy=lay[0][0]+lay[0][1]+TLm.TRACK_BOTTOM_GAP-(H-bar_h)
        self.tvy=int(core.clamp(self.__dict__.get("tvy",0),0,self._max_vy))
        if self.tvy:lay=[(yy-self.tvy,hh) for yy,hh in lay]
        pin=None                                                    # hang Video luon nam trong khung (nhu CapCut): cuon thi cac hang khac luot sau no
        if self._max_vy:
            vy,vh=lay[0];py=max(track_top,min(vy,H-bar_h-TLm.TRACK_BOTTOM_GAP-vh))
            if py!=vy:lay=[(py,vh)]+list(lay[1:]);pin=(py,py+vh)
        self._lanes=lay                                             # (y, cao) tung hang: con tro cua ✨ Tu dung tha clip dung hang
        view_bottom=H-bar_h-TLm.TRACK_BOTTOM_GAP
        bottom=view_bottom                                          # vach phat / vach ranh gioi chay het khung nhu CapCut
        self._track_bounds=(track_top,view_bottom)
        self.tscale=width/span
        origin=self.tleft;edge=TL_X+width
        px=lambda seconds:TL_X+(seconds-origin)*self.tscale
        store=self._tl_store()
        lanes=tuple(zip(TLm.LANE_NAMES,TLm.LANE_COLOURS))        # mau hang giong CapCut: video xanh ngoc, anh / video chong cam, che mo tim, chu do gach, tieng xanh duong (giong doc: xanh ngoc)
        BODY_MIX=(.82,.85,.80,.90,.55)                              # do dam cua than thanh so voi nen (hang 0..4)
        band_bg=T.mix(PANEL,"#ffffff",.028)                    # moi hang co dai nen rieng nhu CapCut, de tach hang
        dark_bg=T.mix(band_bg,"#000000",.22)                   # nen phia sau diem cuoi ban dung
        for r,(yy,hh) in enumerate(lay):
            q.create_rectangle(0,yy,Wd,yy+hh,fill=band_bg,outline="")
        xe=px(float(self.seek.cget("to")))                          # diem cuoi ban dung: phia sau la cho trong (toi hon + vach ranh gioi) de keo lop / vach phat ra thoai mai nhu CapCut
        if xe<edge:
            for r,(yy,hh) in enumerate(lay):
                q.create_rectangle(max(TL_X,xe),yy,Wd,yy+hh,fill=dark_bg,outline="")
            if xe>=TL_X:q.create_line(xe,track_top,xe,bottom,fill=T.BORDER_HI,dash=(4,3))
        def draw_ruler(grid):
            q.create_rectangle(0,RU,Wd,track_top,fill=PANEL,outline="")
            q.create_rectangle(0,0,Wd,RU,fill=PANEL,outline="")                  # thuoc kieu CatCut: vach dung + gio, cac nac nho giua hai moc
            tick=max(.1,10**math.floor(math.log10(span/5)))
            for m in (1,2,5,10):
                if tick*m>=span/7:
                    tick*=m;break
            a=math.ceil((origin-1e-8)/tick)*tick-tick
            while a<origin+span:
                xx=px(a)
                if TL_X<=xx<=edge and a>=-1e-8:
                    q.create_line(xx,5,xx,RU-4,fill=T.BORDER_HI)
                    if xx<=edge-30:q.create_text(xx+5,RU/2,anchor="w",text=TLm.ruler_label(a,tick),fill=MUTED,font=(UI,8))
                for k in range(1,5):
                    xm=px(a+tick*k/5)
                    if TL_X<=xm<=edge and a+tick*k/5>=0:q.create_line(xm,RU-7,xm,RU-4,fill=BORDER)
                a+=tick
            for mk in self.marks():                                     # moc danh dau (M): co nho tren thuoc + vach mo xuong cac hang
                xx=px(mk)
                if TL_X<=xx<=edge:
                    q.create_polygon(xx-4,1,xx+4,1,xx+4,RU-7,xx,RU-3,xx-4,RU-7,fill="#ffb020",outline="")
                    if grid:q.create_line(xx,RU,xx,bottom,fill="#ffb020",dash=(2,4))
        draw_ruler(True)
        self.tboxes=[];self._main_trim_edges={};tiny_runs=[];self.tlheads=[];self._handles=[];picked=None
        multi=self._multi_valid()                             # chon nhieu doan: chi vien trang, khong tay nam mep
        t_at=lambda x:origin+(x-TL_X)/self.tscale
        for r in (TLm.LANE_ORDER if not pin else tuple(r for r in TLm.LANE_ORDER if r)+(0,)):
            label,colour=lanes[r]
            yy,hh=lay[r]
            if pin and r==0:picked=self._tl_pin(q,pin,Wd,xe,edge,dark_bg,band_bg,picked)
            q.create_rectangle(0,yy,TL_X-2,yy+hh,fill=band_bg,outline="")
            ico=max(11,min(15,hh-5))                                            # dau hang chi co bieu tuong (CatCut): loai hang, khoa, an, tat tieng
            if not edit_icons.draw(q,LANE_ICONS[r],18,yy+hh/2,ico,T.mix(PANEL,"#ffffff",.72)):
                q.create_text(12,yy+hh/2,text=label,anchor="w",fill=WHITE,font=FONTS)
            state=TLm.lane_state(self.p,r);dimmed=state.get("hide") or (r==4 and state.get("mute"))
            for n,flag in enumerate(("lock","hide","mute")):                    # nut dau hang: khoa / an (mat) / tat tieng (loa), co dinh cot nen cac hang thang hang nhau
                if flag not in state:continue
                cx=TL_X-6-HEAD_SLOT*(3-n)+HEAD_SLOT/2
                T.lane_icon(q,flag,cx,yy+hh/2,max(10,min(14,hh-6)),state[flag],T.mix(PANEL2,"#ffffff",.5),T.ORANGE)
                self.tlheads.append((r,flag,cx-HEAD_SLOT/2,yy,cx+HEAD_SLOT/2,yy+hh))
            if state.get("lock"):                                                # hang khoa: soc cheo mo duoi cac thanh (khong bam sua duoc)
                tint=T.mix(INPUT if r%2==0 else PANEL,"#ffffff",.07);k=TL_X
                while k<edge:
                    x1,y1,x2,y2=k,yy+hh-2,k+hh-4,yy+2
                    if x2>edge:y2+=x2-edge;x2=edge
                    if x2>x1 and y1>y2:q.create_line(x1,y1,x2,y2,fill=tint)
                    k+=12
            values=[];pos=0
            if r==0:
                for i,o in enumerate(self.p["clips"]):
                    end=pos+core.amount(o)
                    mark=("  ⇋" if o.get("flip") else "")+(f"  {core.clip_speed(o):g}×" if abs(core.clip_speed(o)-1)>=.0005 else "")+("  ✦" if not edit_adjust.is_default(o) else "")+(f"  ♪×{o['gain']:g}" if "gain" in o else "")          # ⇋ da lat · toc do · ✦ co mau / mo dan / xoay
                    if not o.get("gap"):values.append((("clips",i),pos,end,Path(o["path"]).name+mark))
                    pos=end
            elif r==4:
                values=[(("audio",i),o["start"],o["end"],TLm.audio_caption(o)) for i,o in enumerate(self.p["audio"])]
            else:
                values=[(("layers",i),o["start"],o["end"],o.get("text",edit_shapes.describe(o["shape"]) if o.get("shape") else Path(o.get("path","Che mờ")).name)) for i,o in enumerate(self.p["layers"]) if o["kind"] in (("image","video"),("blur",),("text",))[r-1]]
            rowmap={};nsub=1
            if r in (1,2,3,4) and len(values)>1:               # lop chong nhau -> chia hang nho trong cung mot lan (am thanh toi da 3 hang)
                ids,nsub=TLm.stack_rows([(v[1],v[2]) for v in values],TLm.MAX_ROWS)
                rowmap={v[0]:ids[n] for n,v in enumerate(values)}
            dual=nsub>1
            rh=max(7,(hh-2-TLm.SUB_GAP*(nsub-1))//nsub)           # cac hang nho trong cung mot lan cach nhau SUB_GAP px
            few=len(values)<=40                                   # it thanh (chu / anh / hieu ung them tay): thanh nho van ve rong toi thieu de bam keo duoc
            if r in (1,2,3,4) and len(values)>40:               # rat nhieu doan: doan hep hon TINY_PX gop thanh dai lien (nhanh, giong CapCut thu nho het co); co khe thi van tach rieng
                big=[];run=None
                for v in sorted((v for v in values if v[2]>origin and v[1]<origin+span),key=lambda v:v[1]):
                    if (v[2]-v[1])*self.tscale<TINY_PX and v[0]!=self.sel and v[0] not in self._group_selection:
                        x0=max(TL_X,px(v[1]));x1=min(edge,px(v[2]))
                        if run and x0-run[1]<=1.0:run[1]=max(run[1],x1)
                        else:
                            run=[x0,max(x1,x0+1)]
                            tiny_runs.append((r,run))
                    else:big.append(v)
                tint_run=T.mix(T.BG,TLm.VOICE_COLOUR if r==4 else colour,BODY_MIX[r]+.12)
                for rr,(x0,x1) in tiny_runs:
                    if rr==r:q.create_rectangle(x0,yy+3,max(x1,x0+1),yy+hh-3,fill=T.mix(tint_run,T.BG,.55) if dimmed else tint_run,outline="")
                values=big
            for key,a,b,s in values:
                if b<=origin or a>=origin+span:continue
                x=max(TL_X,px(a));sel=key==self.sel or key in self._group_selection;y=min(edge,max(x+(TLm.MIN_BOX_PX if (few or sel) and r!=0 else 2),px(b)))
                top=yy+1+rowmap.get(key,0)*(rh+TLm.SUB_GAP) if dual else yy+2;bot=top+rh if dual else yy+hh-2
                pad=2 if y-x>=12 else 1 if y-x>=6 else 0;gx0,gx1=x+pad,y-pad   # doan ke nhau luon co khe 4 px du phong to / thu nho (vung bam van la x..y)
                o=(self.p["clips"][key[1]] if r==0 else self.p["audio"][key[1]] if r==4 else self.p["layers"][key[1]])
                shade=colour
                if r==4 and TLm.audio_role(o)=="voice":shade=TLm.VOICE_COLOUR      # tieng doc (TTS) xanh ngoc, nhac nen / tieng khac xanh duong
                body=T.mix(T.BG,shade,BODY_MIX[r])
                if r==4:body=T.mix("#04121a",shade,.42)             # nen tieng xanh tham nhu CapCut de cot song noi ro
                edge_col="#ffffff" if sel else ""                                 # nhu CapCut: chi doan dang chon moi co vien (trang)
                if dimmed:                                          # hang dang an / tat tieng: mo di nhu CapCut
                    body=T.mix(body,T.BG,.55)
                X0,Y0,X1,Y1=int(gx0),int(top),int(gx1),int(bot)
                rad=max(0,min(4 if r==0 else 3,(X1-X0)//2,(Y1-Y0)//2))            # bo goc nho nhu CapCut (~4 px): du nhin ra tung doan o ke ho
                if r==0 and not sel and y-x<4:q.create_rectangle(x,top,y+1,bot,fill=body,outline="");rad=0        # clip rat hep (thu nho het co): to dac, khong vien -> khong thanh dai soc day dac
                else:q.create_rectangle(X0,Y0,max(X1,X0+1),Y1,fill=body,outline="")
                grip=key==self.sel and gx1-gx0>=4*HANDLE_W and not multi              # tay nam nam TRONG doan -> chu lui vao
                if key==self.sel and not multi:picked=(key,gx0,top,gx1,bot,a,b)
                text_x=gx0+(11 if grip else 6)
                band=0 if r!=0 or dual else 18 if bot-top>=50 else 13 if bot-top>=30 else 0       # dai ten tren thanh video
                clip_wave=14 if r==0 and band and bot-top>=54 and o.get("audio") and Path(o["path"]).suffix.lower() not in core.PICTURE and o["path"] not in getattr(store,"failed",()) else 0      # song tieng cua clip duoi dai hinh
                if y-x>8 and (not dual or r==4):
                    if r==0 and store and not dual and not dimmed:                 # dai hinh thu nho cua clip
                        pic=Path(o["path"]).suffix.lower() in core.PICTURE
                        csp=core.clip_speed(o)
                        sw=int(gx1)-int(gx0);sh_=max(4,int(bot-top)-band-clip_wave-(0 if clip_wave else 1))
                        strip=TLm.compose_strip(store,o["path"],pic,o["in"]+(t_at(gx0)-a)*csp,csp/self.tscale,sw,sh_,dur=None if pic else o.get("max"),base=(24,36,66))
                        photo=ImageTk.PhotoImage(strip);self._tl_photos.append(photo)
                        q.create_image(int(gx0),top+band,image=photo,anchor="nw")
                        if clip_wave:
                            pk=store.peaks(o["path"])
                            if pk is not None and gx1-gx0>24:
                                self._tl_wave(q,pk,o["in"]+max(0.,(t_at(gx0+4)-a)*csp),o["in"]+max(.01,(t_at(gx1-4)-a)*csp),gx0+4,bot-2,gx1-gx0-8,clip_wave-3,
                                    T.mix(body,"#000000",.34),T.mix(body,"#7fe0ff",.42),volume_line=.5)
                    elif r==4 and store and y-x>10:                 # song am kieu CapCut: cot manh, cho to co dinh cam do, vach am luong ngang
                        pk=store.peaks(o["path"])
                        if pk is not None and gx1-gx0>12:
                            sp=max(.01,float(o.get("speed",1) or 1));inn=core.voice_in(o)
                            head=19 if bot-top>=36 else 15 if bot-top>=26 else 3
                            self._tl_wave(q,pk,inn+max(0.,(t_at(gx0+4)-a)*sp),inn+max(.01,(t_at(gx1-4)-a)*sp),gx0+4,bot-2,gx1-gx0-8,max(3,bot-top-head),
                                body,T.mix(body,"#35c8ff",.62),gain=1. if o.get("gain") is None else o["gain"],volume_line=.55 if bot-top>=30 else None)
                if not dual and r==2 and y-x>12:                    # che mo: soc cheo de khac han cac thanh khac
                    hatch=T.mix(colour,"#ffffff",.30);k=gx0-(bot-top)+8
                    while k<gx1-3:
                        x1,y1,x2,y2=k,bot-3,k+(bot-top-6),top+3
                        if x1<gx0+3:y1-=gx0+3-x1;x1=gx0+3
                        if x2>gx1-3:y2+=x2-(gx1-3);x2=gx1-3
                        if x2>x1 and y1>y2:q.create_line(x1,y1,x2,y2,fill=hatch)
                        k+=9
                if sel and X1-X0>=4:                                # vien trang 2 px nam gon trong doan, goc cong do manh goc ve
                    for box in ((X0+rad,Y0,X1-rad,Y0+2),(X0+rad,Y1-2,X1-rad,Y1),(X0,Y0+rad,X0+2,Y1-rad),(X1-2,Y0+rad,X1,Y1-rad)):
                        q.create_rectangle(*box,fill=edge_col,outline="")
                if rad>=3:                                          # 4 manh goc (khu rang cua) phu len ca hinh thu nho / song tieng
                    self._tl_round(q,X0,Y0,X1,Y1,rad,(dark_bg if X0>=xe else band_bg,dark_bg if X1>xe+1 else band_bg),edge_col if sel else None)
                if not dual and r==3 and y-x>20:                    # chu: the "T" o dau thanh
                    if not edit_icons.draw(q,"text",text_x+5,(top+bot)/2,max(9,min(13,bot-top-9)),"#ffffff"):
                        q.create_text(text_x+5,(top+bot)/2,text="T",fill="#ffffff",font=FONTB)
                    text_x+=16
                count=max(0,int((y-text_x-4)/6))
                if count and (not dual or bot-top>=16):                 # hang con du cao (>= 16 px) cung hien ten / chu
                    txt=s.replace("\n"," ")[:count]
                    cy=top+(band/2+1 if band else 10) if r in (0,4) else (top+bot)/2
                    ink=T.mix("#ffffff",T.BG,.5) if dimmed else "#ffffff"
                    if r==0 and band:                                        # the nho: toc do · ten tep · thoi luong
                        speed=core.clip_speed(o);parts=[s.replace(f"  {speed:g}×","")]
                        if abs(speed-1)>=.0005:parts.insert(0,f"Tốc độ {speed:g}X")
                        parts.append(self._tcfmt(b-a))
                        self._tl_chips(q,parts,text_x,gx1-4,cy,T.mix(body,"#000000",.28),ink,min(15,band-3))
                    elif r==4 and bot-top>=26:
                        said=" ".join(str(o.get("label") or "").split()) or Path(o.get("path","")).name
                        if TLm.audio_role(o)=="voice":
                            if said.startswith("Đọc: "):said=said[5:]
                            parts=["Aa  "+said[:18]+("…" if len(said)>18 else "")]
                            if o.get("voice"):parts.append("Giọng đọc "+str(o["voice"]))
                        else:parts=[said]
                        if o.get("tts_rate") is not None:parts.insert(0,f"{core.displayed_voice_rate(o):.2f}×")
                        self._tl_chips(q,parts,text_x,gx1-4,top+(10 if bot-top>=36 else 8),T.mix(body,"#ffffff",.11),ink,15 if bot-top>=36 else 13)
                    else:
                        if r==0:q.create_text(text_x+1,cy+1,text=txt,anchor="w",fill="#000000",font=FONTS)
                        q.create_text(text_x,cy,text=txt,anchor="w",fill=ink,font=FONTS)
                if r==0 and not o.get("gap"):
                    left_vis=px(a)>=TL_X-1;right_vis=px(b)<=edge+1
                    self._main_trim_edges[key]=(left_vis,right_vis)
                try:kobj=self.p[key[0]][key[1]] if key[0] in ("clips","layers","audio") else None
                except (IndexError,KeyError,TypeError):kobj=None
                if kobj is not None and kobj.get("kf"):                          # khung hinh chinh: hinh thoi vang tren khoi (kieu CapCut)
                    my=(top+bot)/2
                    for pt in edit_keyframes.points(kobj):
                        tx=px(a+pt["t"])
                        if x-1<=tx<=y+1:q.create_polygon(tx,my-5,tx+5,my,tx,my+5,tx-5,my,fill="#ffd23b",outline="#0b0f14")
                self.tboxes.append((key,x,top,y,bot,px(b)<=edge+1))
        if picked and not self.rendering and not self._locked(picked[0],say=False):self._paint_handles(q,picked,px,edge)
        for o in self.suggestions:
            if o["end"]>origin and o["start"]<origin+span:
                q.create_rectangle(max(TL_X,px(o["start"])),lay[2][0],min(edge,px(o["end"])),lay[2][0]+lay[2][1],outline=T.ORANGE,dash=(4,3))
        if self.tvy:draw_ruler(False)             # che thanh cuon len khoi vung hang, ke ca moc che mo
        q.create_rectangle(0,view_bottom,Wd,H,fill=PANEL,outline="")
        rect=self._marquee_rect
        if rect:q.create_rectangle(*rect,outline=MINT,dash=(4,2),width=1)
        snap_t=getattr(self,"_snap_t",None)
        if snap_t is not None and self.drag and TL_X<=px(snap_t)<=edge:             # dang keo va dinh bam vao moc: ke vach nhu CapCut
            q.create_line(px(snap_t),2,px(snap_t),bottom+2,fill=T.ORANGE,width=1,dash=(3,2))
        xx=px(self.t)
        if hb:                                                              # thanh cuon ngang: dai moc + con truot, keo con truot / bam vao dai de lia nhu CapCut
            tx0,tw=hb;by0=H-bar_h+2;by1=H-3
            q.create_rectangle(TL_X,by0,edge,by1,fill=T.mix(PANEL,"#ffffff",.05),outline="")
            hot=bool(self.drag and self.drag[0]=="hbar")
            T.rrect(q,TL_X+tx0,by0,TL_X+tx0+tw,by1,3,fill=T.mix(PANEL,"#ffffff",.42 if hot else .26),outline="")
            self._hbar=(TL_X,H-bar_h,edge,H,TL_X+tx0,TL_X+tx0+tw)
        else:self._hbar=None
        self._paint_playhead(q,xx,edge,H,RU)
        self._tl_sig=self._tl_signature();self._tl_geo=(TL_X,edge,H,RU,origin,self.tscale)     # dung cho draw_playhead: nhung gi co dinh khi phat
        self.tc.configure(text=f"{self.tzoom:.1f}×")
        self.tc_now.configure(text=self._tcfmt(self.t));self.tc_total.configure(text="/ "+self._tcfmt(float(self.seek.cget("to"))))                # thoi luong that cua ban dung (khong tinh cho trong cuoi thuoc)
    def _tl_pin(self,q,pin,Wd,xe,edge,dark_bg,band_bg,picked):
        """Che phan cac hang dang luot sau hang Video duoc ghim, va bo vung bam cua phan bi che."""
        y0,y1=pin
        q.create_rectangle(0,y0-1,Wd,y1+1,fill=band_bg,outline="")
        if xe<edge:
            q.create_rectangle(max(TL_X,xe),y0,Wd,y1,fill=dark_bg,outline="")
            if xe>=TL_X:q.create_line(xe,y0,xe,y1,fill=T.BORDER_HI,dash=(4,3))
        q.create_line(0,y0-2,Wd,y0-2,fill=T.BORDER_HI)
        def cut(top,bot):                              # phan con thay duoc cua mot o (None = bi che het)
            if bot<=y0 or top>=y1:return top,bot
            if top<y0:return top,y0
            if bot>y1:return y1,bot
            return None
        boxes=[]
        for key,x0,top,x1,bot,end in self.tboxes:
            seen=cut(top,bot)
            if seen:boxes.append((key,x0,seen[0],x1,seen[1],end))
        self.tboxes=boxes
        heads=[]
        for r,flag,x0,top,x1,bot in self.tlheads:
            seen=cut(top,bot)
            if seen:heads.append((r,flag,x0,seen[0],x1,seen[1]))
        self.tlheads=heads
        if picked and picked[2]<y1 and picked[4]>y0:return None
        return picked
    def _paint_handles(self,q,picked,px,edge):
        """Tay nam trang o hai dau doan dang chon (kieu CapCut): keo de chinh mep, uu tien hon doan ke ben nen khong bi an nham."""
        key,x0,top,x1,bot,a,b=picked
        x0,x1=int(x0),int(x1);rad=max(0,min(4 if key[0]=="clips" else 3,(x1-x0)//2,int(bot-top)//2))
        inside=x1-x0>=4*HANDLE_W                          # doan hep: tay nam moc ra ngoai de giua doan con cho de keo di
        for side,visible,h0 in (("left",px(a)>=TL_X-1,x0 if inside else x0-HANDLE_W),("right",px(b)<=edge+1,x1-HANDLE_W if inside else x1)):
            if not visible or key[0]=="clips" and x1-x0<14:continue
            # nhu CapCut: khung trang manh bo goc, hai canh ben day hon mot chut va co vach nam nho
            f0=h0 if (side=="left")==inside else h0+HANDLE_W-5    # ve manh 5 px sat mep doan; vung bam van rong nhu cu
            T.rrect(q,f0,top+max(0,rad-3),f0+5,bot-max(0,rad-3),3,fill="#ffffff",outline="")
            mid=f0+2.5;half=max(2,min(5,(bot-top)*.16));cy=(top+bot)/2
            q.create_line(mid,cy-half,mid,cy+half,fill="#8b9199",width=1)
            grow=(5,3) if side=="left" else (3,5)          # vung bam rong hon hinh ve mot chut, nhat la phia ngoai
            self._handles.append((key,side,h0-grow[0],top-2,h0+HANDLE_W+grow[1],bot+2))
    def _handle_at(self,x,y):
        """(o trong tboxes, "left" / "right") neu con tro dang o tay nam cua doan dang chon."""
        for key,side,x0,y0,x1,y1 in self.__dict__.get("_handles",()):
            if key==self.sel and x0<=x<=x1 and y0<=y<=y1:
                for box in self.tboxes:
                    if box[0]==key:return box,side
        return None
    def _tl_round(self,q,x0,y0,x1,y1,r,bgs,line=None):
        """Bo goc mot doan tren timeline: 4 manh anh khu rang cua (ngoai cung = mau nen hang, `line` = vien trang 2 px khi dang chon, ben trong trong suot).
        Tk tren Windows khong khu rang cua duoc da giac nen goc bo bang create_polygon nhin gan nhu vuong."""
        try:
            cache=self.__dict__.setdefault("_tl_corner_cache",{})
            for n,(dx,dy,anchor,px_,py_) in enumerate(((0,0,"nw",x0,y0),(1,0,"ne",x1,y0),(0,1,"sw",x0,y1),(1,1,"se",x1,y1))):
                bg=bgs[dx];key=(r,bg,line,n)
                photo=cache.get(key)
                if photo is None:
                    k=4;d=2*r*k
                    big=Image.new("RGBA",(d,d),bg)
                    pen=ImageDraw.Draw(big)
                    if line:
                        pen.ellipse((0,0,d-1,d-1),fill=line)
                        pen.ellipse((2*k,2*k,d-1-2*k,d-1-2*k),fill=(0,0,0,0))
                    else:pen.ellipse((0,0,d-1,d-1),fill=(0,0,0,0))
                    small=big.resize((2*r,2*r),Image.LANCZOS)
                    if len(cache)>200:cache.clear()
                    photo=cache[key]=ImageTk.PhotoImage(small.crop((r*dx,r*dy,r*dx+r,r*dy+r)),master=q)
                self._tl_photos.append(photo)
                q.create_image(px_,py_,image=photo,anchor=anchor)
        except Exception:
            pass                                                        # khong ve duoc anh: doan vuong goc, moi thao tac van nhu cu
    def _tl_text_w(self,text):
        try:
            f=self.__dict__.get("_tl_font")
            if f is None:f=self._tl_font=font.Font(root=self,font=FONTS)
            return int(f.measure(text))
        except Exception:return len(text)*7
    def _tl_chips(self,q,parts,x,right,cy,bg,ink,h):
        """Cac the chu nho noi tiep nhau tren dau doan; cai nao khong du cho thi cat bot / bo."""
        for text in parts:
            room=right-x-8
            if room<14:return
            if self._tl_text_w(text)>room:
                text=text[:max(1,int(len(text)*room/max(1,self._tl_text_w(text))))]
            w=self._tl_text_w(text)+8
            T.rrect(q,x,cy-h/2,x+w,cy+h/2,4,fill=bg,outline="")
            q.create_text(x+4,cy,text=text,anchor="w",fill=ink,font=FONTS)
            x+=w+4
    def _tl_wave(self,q,peaks,s0,s1,x,bottom,width,height,bg,bar,gain=1.,volume_line=None):
        """Dat anh song am cua doan nguon [s0, s1] giay vao o rong `width`, day o `bottom`."""
        width=int(width);height=int(height)
        if width<4 or height<3:return
        vals=TLm.wave_columns(peaks,TLm.PEAK_RATE,s0,s1,max(1,width//3))
        photo=ImageTk.PhotoImage(TLm.wave_image(vals,width,height,bg,bar,gain=gain,volume_line=volume_line));self._tl_photos.append(photo)
        q.create_image(int(x),int(bottom)-height,image=photo,anchor="nw",tags=("wave",))
    @staticmethod
    def _paint_playhead(q,xx,edge,H,RU):
        if TL_X<=xx<=edge:
            q.create_line(xx,0,xx,H,fill=PLAYHEAD,width=1,tags=("ph",))                 # vach phat trang manh, chay tu dinh toi day khung, nhu CatCut
            q.create_polygon(xx-5,2,xx-3,0,xx+3,0,xx+5,2,xx+5,9,xx,15,xx-5,9,fill=PANEL,outline=PLAYHEAD,width=2,tags=("ph",))
    def _tl_signature(self):
        """Nhung gi quyet dinh hinh cua timeline NGOAI vach phat: doi cai nao la phai ve lai ca timeline."""
        q=self.timeline
        return (q.winfo_width(),q.winfo_height(),self.tleft,self.tzoom,self.__dict__.get("tvy",0),self.sel,self._group_selection,self._marquee_rect,bool(self.drag),id(self.p),
                len(self.p["clips"]),len(self.p["audio"]),len(self.p["layers"]),len(self.suggestions),float(self.seek.cget("to")),
                tuple(core.lane_flag(self.p,r,f) for r in range(5) for f in ("hide","lock","mute")),getattr(self,"_snap_t",None))
    def draw_playhead(self):
        """Dang phat: moi nhip dong ho chi doi cho vach phat + dong ho, KHONG ve lai ca timeline (du an 11 gio co hang chuc nghin thanh:
        ve lai ca timeline ton ~80 ms moi lan, 22 lan / giay → giat). Cua so nhin / chon / so lop doi thi ve lai nhu thuong."""
        geo=getattr(self,"_tl_geo",None)
        if geo is None or getattr(self,"_tl_sig",None)!=self._tl_signature():
            return self.draw_timeline()
        TLx,edge,H,RU,origin,scale=geo;q=self.timeline
        q.delete("ph");self._paint_playhead(q,TLx+(self.t-origin)*scale,edge,H,RU)
        self.tc_now.configure(text=self._tcfmt(self.t))
    @staticmethod
    def _tcfmt(t):
        t=max(0.,t);m=int(t//60);sec=t-m*60
        if m>=60:return f"{m//60}:{m%60:02d}:{sec:05.2f}"
        return f"{m:02d}:{sec:05.2f}"
    def toggle_lane(self,r,flag):
        """Bấm 👁 / 🔒 / 🔊 ở đầu hàng: ẩn hàng khỏi khung xem và bản xuất, khóa hàng (không chọn / kéo / xóa được), hoặc tắt tiếng hàng đó. Hoàn tác được."""
        if flag not in TLm.lane_buttons(r):return
        if self._export_lock():return
        self.checkpoint()
        on=TLm.toggle_lane(self.p,r,flag)
        name=TLm.LANE_NAMES[r]
        if flag in ("hide","mute"):self.on_hide()                  # dang xem co tieng: dung lai, bam xem lai se theo cai moi
        if flag=="lock" and on and self.sel and TLm.lane_of(self.sel[0],self.current())==r:self.sel=None
        self.message.set({"hide":(f"Đã ẩn hàng «{name}» — không hiện trong khung xem và video xuất." if on else f"Đã hiện lại hàng «{name}»."),
                          "lock":(f"Đã khóa hàng «{name}» — không chọn, kéo, cắt hay xóa được cho tới khi mở khóa." if on else f"Đã mở khóa hàng «{name}»."),
                          "mute":(f"Đã tắt tiếng hàng «{name}» — không nghe khi xem và không có trong video xuất." if on else f"Đã bật lại tiếng hàng «{name}».")}[flag])
        self.refresh()
    def _head_press(self,e):
        lo,hi=getattr(self,"_track_bounds",(TLm.TRACK_TOP,float("inf")))
        if not lo<=e.y<=hi:return False
        for r,flag,x0,y0,x1,y1 in getattr(self,"tlheads",[]):
            if x0<=e.x<=x1 and y0<=e.y<=y1:
                self.toggle_lane(r,flag);return True
        return False
    def t_press(self,e):
        self.on_hide();self.timeline.focus_set()
        if e.x<TL_X-2:                                              # cot dau hang: bam nut an / khoa / tat tieng, khong lam nhay vach phat
            if self._head_press(e) is False and self.__dict__.get("_max_vy",0)>0:self.drag=("tvscroll",e.y,self.tvy,None,None,None)      # giu chuot keo cot nay de cuon cac hang
            return
        if self.__dict__.get("tool")=="blade" and not self.rendering and e.x>=TL_X and self._blade_at(e):
            self.drag=None;return
        bar=getattr(self,"_hbar",None)
        if bar and e.y>=bar[1]:                                     # thanh cuon ngang o day: keo con truot, hoac bam vao dai de dua con truot toi do
            grab=e.x-bar[4] if bar[4]<=e.x<=bar[5] else (bar[5]-bar[4])/2
            self.drag=("hbar",grab,None,None,None,None);self._hbar_to(e.x);return
        top,bottom=getattr(self,"_track_bounds",(TLm.TRACK_TOP,float("inf")))
        in_tracks=top<=e.y<bottom and e.x>=TL_X
        state=getattr(e,"state",0)
        toggle=isinstance(state,int) and bool(state&0x4 or (sys.platform=="darwin" and state&0x8))
        locked_hit=False
        grip=Page._handle_at(self,e.x,e.y) if in_tracks and not toggle else None      # tay nam cua doan dang chon duoc uu tien
        for key,x,y,x2,y2,has_end in ([grip[0]] if grip else reversed(self.tboxes)):
            if self.rendering:break                                 # dang xuat: bam len khoi chi la luot xem, khong chon / keo / doi mep duoc
            if grip or x<=e.x<=x2 and y<=e.y<=y2 and in_tracks:        # (thuoc thoi gian ve de len tren khi cac hang da cuon len: bam vao do la luot xem)
                if self._locked(key,say=False):
                    locked_hit=True;continue                       # hàng khóa: tua được, không chọn
                if toggle:
                    group=set(self._group_selection or ({self.sel} if self.sel else ()))
                    group.symmetric_difference_update((key,))
                    self._select_group(group,show=True);return
                self._group_selection=frozenset();self._multi=None
                self.sel=key;self.inspect();o=self.current()
                if key[0]!="clips":
                    zone=grip[1] if grip else TLm.hit_zone(e.x,x,x2)
                    if zone=="right" and not has_end:zone="move"      # mep phai nam ngoai man hinh: khong keo mep
                    self.drag=("timeline",e.x,e.y,copy.copy(o),zone,TLm.snap_points(self.p,self.t,exclude=key,main=self.snap_auto,auto=self.snap_auto))
                    # Selection alone must not seek, including audio, captions and overlays.
                else:
                    # Clip click only selects. Store the grab offset for drag; the ruler still seeks.
                    lv,rv=getattr(self,"_main_trim_edges",{}).get(key,(True,has_end))
                    zone=grip[1] if grip else TLm.video_edge(e.x,x,x2,lv,rv)
                    if zone!="move" and not o.get("gap"):
                        st=dict(clips=tuple(self.p["clips"]), index=key[1], magnet=self.snap_main, dirty=self.dirty, redo=self.redo)
                        self.drag=("clip_edge",e.x,e.y,st,zone,None)
                    elif len(self.p["clips"])>1:
                        a=sum(core.amount(c) for c in self.p["clips"][:key[1]])
                        off=core.clamp(self.tleft+(e.x-TL_X)/self.tscale-a,0.,core.amount(o))
                        self.drag=("clip",e.x,e.y,{"off":off,"moved":False,"dirty":self.dirty,"redo":self.redo},None,None)
                self.draw_timeline();self.draw();return
        if self.rendering:
            for key,x,y,x2,y2,has_end in self.tboxes:
                if x<=e.x<=x2 and y<=e.y<=y2 and e.y>=TLm.RULER:self._export_lock();break        # bam / keo vao khoi luc dang xuat: bao da khoa (van tua duoc)
        points=TLm.snap_points(self.p,None,main=self.snap_auto,auto=self.snap_auto)
        if not self.rendering and in_tracks and not locked_hit:
            # Bấm vào khoảng trống vẫn tua; giữ và kéo bắt đầu chọn cụm, không đổi clip.
            previous=self._group_selection or ({self.sel} if self.sel else ())
            self._select_group(previous if toggle else ())
            self.drag=("marquee",e.x,e.y,frozenset(previous) if toggle else frozenset(),self.t,points)
            # Giữ thao tác bấm chỗ trống để tua được ngay như cũ.
            self._scrub_to(e.x)
            self._snap_t=None
            return
        if locked_hit and in_tracks:self._select_group(())
        self.drag=("scrub",e.x,e.y,None,None,points)
        self._scrub_to(e.x)
    def _clear_group(self,event=None):
        if self.drag and self.drag[0]!="marquee":return "break"
        self.drag=None;self._marquee_rect=None;self._snap_t=None
        self._select_group(())
        return "break"
    def _select_group(self,keys,show=False):
        self._group_selection=frozenset(keys)
        self.sel=next(iter(self._group_selection)) if len(self._group_selection)==1 else None
        self._multi_begin()
        if show and self._group_selection:self.message.set(self._group_text())
        self.inspect();self.draw_timeline();self.draw()
    def _group_text(self):
        n=len(self._group_selection)
        if self._multi_valid():return f"Đã chọn {n} đoạn/lớp. Chỉnh ở bảng bên phải là áp cho cả {len(self._multi['ids'])} đoạn video; Delete để xóa cả cụm."
        return f"Đã chọn {n} đoạn/lớp. Bấm Delete để xóa cả cụm."
    def _multi_sig(self,ids,primary):
        q=self.p["clips"]
        return (len(q),q[primary]["path"],tuple((q[i]["path"],q[i].get("in"),q[i].get("out")) for i in ids if i!=primary))
    def _multi_begin(self):
        """Chon tu 2 doan video tro len (kieu CapCut): bang thuoc tinh hien theo mot doan «chinh» (doan duoi vach phat), sua muc nao ap cho ca cum."""
        self._multi=None
        q=self.p["clips"];group=self._group_selection
        ids=sorted(i for lane,i in group if lane=="clips" and 0<=i<len(q) and not q[i].get("gap"))
        if len(ids)<2:return
        if any(lane=="layers" and 0<=i<len(self.p["layers"]) and self.p["layers"][i].get("kind")=="text" for lane,i in group):return      # co dong chu: giu bang «Đọc văn bản» nhieu dong nhu cu
        under=self._clip_index_at(self.t)
        primary=under if under in ids else ids[0]
        self.sel=("clips",primary)
        self._multi=dict(keys=group,ids=ids,primary=primary,sig=self._multi_sig(ids,primary),base=edit_attrs.multi_snapshot(q[primary]))
    def _multi_valid(self):
        m=self._multi
        if not m or self.sel!=("clips",m["primary"]) or max(m["ids"])>=len(self.p["clips"]):return False
        return self._multi_sig(m["ids"],m["primary"])==m["sig"]
    def _multi_sync(self,force=()):
        """Chep nhung muc vua doi o doan «chinh» (va cac muc `force`) sang cac doan con lai trong cum; giu cum (luu hoan tac xoa cum). Tra ve so doan da doi."""
        m=self._multi
        if not m:return 0
        if not self._multi_valid():
            self._multi=None;return 0
        self._group_selection=m["keys"]
        src=self.p["clips"][m["primary"]];base=m["base"]
        keys=[k for k in edit_attrs.MULTI if src.get(k)!=base.get(k) or (k in src)!=(k in base)]
        keys+=[k for k in force if k not in keys]
        if not keys:return 0
        n=0
        for i in m["ids"]:
            if i==m["primary"] or self._locked(("clips",i),say=False):continue
            c=self.p["clips"][i];new=edit_attrs.multi_apply(src,c,keys)
            if new is not None:c.clear();c.update(new);n+=1
        m["base"]=edit_attrs.multi_snapshot(src)
        return n
    def _multi_force(self,keys):
        """Chon dung muc ma doan «chinh» dang co san: van ap cho cac doan con lai (mot buoc hoan tac)."""
        if not self._multi_valid() or self._export_lock(say=False):return
        m=self._multi;src=self.p["clips"][m["primary"]]
        if not any(i!=m["primary"] and not self._locked(("clips",i),say=False) and edit_attrs.multi_apply(src,self.p["clips"][i],keys) for i in m["ids"]):return
        self.checkpoint();self._multi_sync(force=keys);self.refresh()
    def _move_marquee(self,e):
        if self.rendering:return
        _,ox,oy,previous,old_t,_=self.drag
        first=self._marquee_rect is None
        if first:
            if max(abs(e.x-ox),abs(e.y-oy))<4:return
            self.t=old_t;self.scale.set(self.t)
        top,bottom=getattr(self,"_track_bounds",(TLm.TRACK_TOP,float("inf")))
        edge=max(TL_X,self.timeline.winfo_width()-10)
        ex=core.clamp(e.x,TL_X,edge);ey=core.clamp(e.y,top,bottom)
        x0,x1=sorted((core.clamp(ox,TL_X,edge),ex));y0,y1=sorted((oy,ey))
        self._marquee_rect=(x0,y0,x1,y1)
        keys={key for key,x,y,x2,y2,_ in self.tboxes if x<x1 and x2>x0 and y<y1 and y2>y0
              and not self._locked(key,say=False)}
        if not first and keys|previous==self._group_selection:return self.draw_timeline()      # cum khong doi: chi ve lai khung quet (khoi dung lai bang thuoc tinh moi nhich chuot)
        self._select_group(keys|previous)
    def _hbar_to(self,x):
        total,span=self._t_window();bar=self._hbar
        if not bar:return
        self.tleft=TLm.hbar_left(total,span,bar[2]-bar[0],x-self.drag[1]-bar[0])
        self._tl_soon()
    def _scrub_to(self,x):
        total=float(self.seek.cget("to"))
        t=core.clamp(self.tleft+(x-TL_X)/self.tscale,0,total)
        t,hit=TLm.snap(t,self.drag[5],TLm.SNAP_PX/max(.01,self.tscale))
        self.t=core.clamp(t,0,total);self._snap_t=self.t if hit else None;self.scale.set(self.t)
        self._drag_soon()
    def t_motion(self,e):
        if self.drag and self.drag[0]=="marquee":return self._move_marquee(e)
        if self.drag and self.drag[0]=="hbar":return self._hbar_to(e.x)
        if self.drag and self.drag[0]=="tvscroll":
            self._tv_hand=True;self.tvy=int(core.clamp(self.drag[2]-(e.y-self.drag[1]),0,self.__dict__.get("_max_vy",0)));return self.draw_timeline()
        if self.drag and self.drag[0]=="scrub":return self._scrub_to(e.x)
        if self.drag and self.drag[0]=="clip":return self._clip_drag(e)
        if self.drag and self.drag[0]=="clip_edge":
            if self._export_lock(say=False):return
            _,x,_,st,zone,_=self.drag
            if abs(e.x-x)<2 and not self.drag_recorded:return
            clips,i=TLm.resize_main_clip(st["clips"],st["index"],zone,(e.x-x)/max(.01,self.tscale),st["magnet"],self.p.get("fps",30))
            if list(clips)==self.p["clips"]:return
            self.drag_checkpoint(None)
            self.p["clips"][:]=clips;self.sel=("clips",i);self._ctab=None
            self._drag_soon();return

        if not self.drag or self.drag[0]!="timeline":return
        if self._export_lock(say=False):self.drag=None;return
        _,x,y,orig,zone,points=self.drag;delta=(e.x-x)/max(.01,self.tscale)
        self.drag_checkpoint(orig)
        r=self.current()
        s0,e0,hit=TLm.drag_times(zone,orig["start"],orig["end"],delta,points,TLm.SNAP_PX/max(.01,self.tscale),.1)
        r["start"],r["end"]=s0,e0
        self._snap_t=hit
        self._drag_soon()
    def _clip_drag(self,e):
        """Keo mot clip tren hang Video: clip doi cho NGAY khi tam no qua giua clip ben canh (cac clip van lien nhau, khong de lo trong).
        Chi mot moc Hoan tac cho ca lan keo; keo xong ma ve lai cho cu thi bo moc do di."""
        if self._export_lock(say=False):self.drag=None;return
        _,x,y,st,_,_=self.drag;q=self.p["clips"]
        if not st["moved"] and abs(e.x-x)<TLm.CLIP_DRAG_PX:return
        st["moved"]=True
        i=self.sel[1] if self.sel and self.sel[0]=="clips" else -1
        if not 0<=i<len(q) or self._locked(self.sel,say=False):return
        amounts=[core.amount(c) for c in q]
        now=self.tleft+(e.x-TL_X)/self.tscale                       # thoi diem dang tro toi
        if not self.snap_main:
            wanted=now-st["off"]
            if self.snap_auto:
                wanted,_=TLm.snap(wanted,TLm.snap_points(self.p,self.t,exclude=self.sel),TLm.SNAP_PX/max(.01,self.tscale))
            result,j,a=TLm.move_into_gap(q,i,wanted)
            if result==q:return
            self.drag_checkpoint(None)
            # Keep the same list object so drag and undo handle both magnet settings.
            q[:]=result;self.sel=("clips",j);self._ctab=None
            self.t=a+st["off"];self.scale.set(self.t)
            self._drag_soon();return
        j=TLm.clip_drop_index(amounts,i,now-st["off"]+amounts[i]/2.)
        if j==i:return
        self.drag_checkpoint(None)
        q.insert(j,q.pop(i));self.sel=("clips",j);self._ctab=None
        a=sum(amounts[:j]) if j<i else sum(amounts[:i])+sum(amounts[i+1:j+1])      # dau clip o cho moi
        self.t=core.clamp(a+st["off"],a,a+amounts[i]);self.scale.set(self.t)       # vach phat di theo clip: khung xem van la clip dang keo
        self._drag_soon()
    def _drag_soon(self):
        """Keo thanh: gop cac lan ve lai (toi da ~60 lan/giay) de timeline dai hang nghin lop van muot."""
        if getattr(self,"_drag_wait",False):return
        self._drag_wait=True
        def go():
            self._drag_wait=False
            if self.drag:
                self.inspect();self.draw_timeline();self.draw()
        self.after(16,go)
    def t_hover(self,e):
        """Con tro doi thanh mui ten ngang khi dung o mep thanh (bao la keo doi duoc thoi diem), nhu CapCut."""
        if self.drag:return
        cur=""
        top,bottom=getattr(self,"_track_bounds",(TLm.TRACK_TOP,float("inf")))
        grip=Page._handle_at(self,e.x,e.y) if not self.rendering and top<=e.y<bottom else None
        if grip:cur="sb_h_double_arrow"
        for key,x,y,x2,y2,has_end in ([] if grip or self.rendering or not top<=e.y<bottom else reversed(self.tboxes)):
            if x<=e.x<=x2 and y<=e.y<=y2:
                if key[0]!="clips":
                    z=TLm.hit_zone(e.x,x,x2)
                    cur="sb_h_double_arrow" if (z=="left" or (z=="right" and has_end)) else "hand2"
                elif not self._locked(key,say=False):
                    lv,rv=getattr(self,"_main_trim_edges",{}).get(key,(True,has_end))
                    z=TLm.video_edge(e.x,x,x2,lv,rv)
                    cur="sb_h_double_arrow" if z!="move" else ("hand2" if len(self.p["clips"])>1 else "")
                break
        if cur!=getattr(self,"_hover_cur",None):
            self._hover_cur=cur
            try:self.timeline.configure(cursor=cur)
            except tk.TclError:pass
    @staticmethod
    def _side_hit(px,py,box):
        a,b,d,e=box
        if d-a<15 or abs(py-(b+e)/2)>8:return 0
        return -1 if abs(px-a)<=6 else 1 if abs(px-d)<=6 else 0
    def p_hover(self,e):
        if self.drag:return
        if (self.__dict__.get("pen") is True):
            if self.__dict__.get("_preview_hover")!="pencil":
                self._preview_hover="pencil"
                try:self.preview.configure(cursor="pencil")
                except tk.TclError:pass
            return
        cursor=""
        if not self.rendering and self.sel and self.sel[0]=="layers":
            j=self.sel[1];layer=self.p["layers"][j]
            if layer.get("kind")=="text" and not self._locked(self.sel,say=False):
                bb=next((bb for i,bb in getattr(self,"boxes",[]) if i==j),None)
                if bb and self._side_hit(e.x,e.y,bb):cursor="sb_h_double_arrow"
        geo=self.__dict__.get("_clip_geo")
        if not self.rendering and geo and not cursor:                    # hinh clip dang chon: tro vao nut goc = co gian, vao trong hop = di chuyen
            bx0,by0,bx1,by1=geo["box"]
            if self._corner_hit(e.x,e.y,geo["box"],True):cursor="sizing"
            elif bx0<=e.x<=bx1 and by0<=e.y<=by1:cursor="fleur"
        if cursor!=self.__dict__.get("_preview_hover"):
            self._preview_hover=cursor
            try:self.preview.configure(cursor=cursor)
            except tk.TclError:pass
    def _layers_at(self,px,py):
        """Cac lop nam duoi con tro trong khung xem: lop NHO HON dung truoc (khoi bi khung chu to de mat), bang nhau thi lop ve sau (o tren) truoc."""
        found=sorted((abs((x2-x)*(y2-y)),-n,j,(x,y,x2,y2)) for n,(j,(x,y,x2,y2)) in enumerate(getattr(self,"boxes",[])) if x-6<=px<=x2+6 and y-6<=py<=y2+6)
        return [(j,bb) for _,_,j,bb in found]
    def p_press(self,e):
        self.on_hide();self.preview.focus_set()
        if self.__dict__.get("_track_pick") is not None and not self.rendering:self._track_pick=(self._track_pick[0],None);self._track_drag(e);return
        if (self.__dict__.get("pen") is True) and not self.rendering:self._pen_press(e);return
        group=self._group_selection
        self._group_selection=frozenset()
        cg={i for lane,i in group if lane=="clips"}
        self._xform_scope=cg if len(cg)>=2 else None                  # quet chon nhieu clip roi keo 1 clip trong khung xem: ap cho ca cum
        self._xform_n=0
        if self.rendering:
            for j,(x,y,x2,y2) in getattr(self,"boxes",[]):
                if x-6<=e.x<=x2+6 and y-6<=e.y<=y2+6:self._export_lock();break
            return                                                  # dang xuat: khong chon / keo / doi co lop trong khung xem
        db=self.__dict__.get("_del_btn")
        if db and (e.x-db[0])**2+(e.y-db[1])**2<=100 and 0<=db[2]<len(self.p["layers"]):
            if self._locked(("layers",db[2])):return
            self.sel=("layers",db[2]);self.remove();return
        rb=self.__dict__.get("_rot_btn")
        if rb and (e.x-rb[0])**2+(e.y-rb[1])**2<=100 and 0<=rb[2]<len(self.p["layers"]):
            if self._locked(("layers",rb[2])):return
            self.sel=("layers",rb[2]);self.drag=("rot",rb[3],rb[2]);self.drag_recorded=False;return
        self._cycle=None
        hits=self._layers_at(e.x,e.y)
        if hits:
            free={j:bb for j,bb in hits if not self._locked(("layers",j),say=False)}
            if not free:self._locked(("layers",hits[0][0]));return                # hang khoa: khong chon / keo lop trong khung xem
            order=list(free);cur=self.sel[1] if self.sel and self.sel[0]=="layers" and self.sel[1] in free else None
            last=self.__dict__.get("_last_pick");self._last_pick=(e.x,e.y)
            again=cur is not None and last is not None and abs(e.x-last[0])<=4 and abs(e.y-last[1])<=4        # bam lai dung cho cu
            handle=cur is not None and bool(self._corner_hit(e.x,e.y,free[cur],True) or (self.p["layers"][cur]["kind"]=="text" and self._side_hit(e.x,e.y,free[cur])))
            j=cur if (again or handle) else order[0]                               # nut goc / thanh ben cua lop dang chon luon duoc uu tien
            if again and not handle and len(order)>1:self._cycle=order[(order.index(cur)+1)%len(order)]   # tha chuot ma khong keo: chuyen sang lop nam duoi
            x,y,x2,y2=free[j]
            was=self.sel==("layers",j);self.sel=("layers",j);self.inspect();self.draw_timeline()
            _,_,fw,fh=self.geom();self._view_ext=((x2-x)/max(1,fw),(y2-y)/max(1,fh))
            txt=self.current()["kind"]=="text"
            side=self._side_hit(e.x,e.y,(x,y,x2,y2)) if was and txt else 0
            grip=("width",side) if side else self._corner_hit(e.x,e.y,(x,y,x2,y2),was)
            self.drag=("view",e.x,e.y,copy.copy(self.current()),grip)
            self._link=None
            if not side and self.__dict__.get("snap_link",True) and self.p["layers"][j]["kind"]=="text":     # «Liên kết» bat + dang keo mot dong phu de: cac dong phu de con lai di theo cung luc
                group=core.linked_subs(self.p["layers"],self.p["layers"][j])
                if len(group)>1:self._link=[(l,l.get("x",core.SUB_X),l.get("y",core.SUB_Y),l.get("size",.048)) for l in group if l is not self.p["layers"][j]]
            self.draw();return
        x,y,w,h=self.geom()
        geo=self._xform_geo(x,y,w,h)
        if geo:                                                     # clip hang Video dang chon (vach phat nam trong clip): bam nut goc = co gian, bam trong hinh = di chuyen
            bx0,by0,bx1,by1=geo["box"]
            grip=self._corner_hit(e.x,e.y,geo["box"],True)
            if grip or (bx0<=e.x<=bx1 and by0<=e.y<=by1 and x<=e.x<x+w and y<=e.y<y+h):
                if self._locked(("clips",geo["i"])):return
                self._start_vclip_drag(e,geo,grip);return
        if x<=e.x<x+w and y<=e.y<y+h and not core.lane_flag(self.p,0,"hide"):
            i=self._clip_index_at(self.t)
            if i>=0:
                if self._locked(("clips",i)):return
                self.sel=("clips",i);self.inspect();self.draw_timeline();self.draw()
                geo=self._xform_geo(x,y,w,h)                       # bam thang vao hinh la keo duoc ngay (khong can bam hai lan)
                if geo and geo["box"][0]<=e.x<=geo["box"][2] and geo["box"][1]<=e.y<=geo["box"][3]:self._start_vclip_drag(e,geo,False)
                return
        if group or self.sel:
            self.sel=None;self.inspect();self.draw_timeline();self.draw()
    def _corner_hit(self,px,py,box,selected):
        """Bam trung nut o goc khung chon -> (sx, sy) = huong goc (-1 trai/tren, +1 phai/duoi), khong thi False. Goc duoi-phai luon la nut doi kich thuoc; ba goc con lai chi khi lop dang duoc chon va khung du lon de van con cho keo di chuyen."""
        x,y,x2,y2=box
        if abs(px-x2)<10 and abs(py-y2)<10:return (1,1)
        r=min(9,max(5,(y2-y)/3))                                    # vung bam nho lai theo chieu cao khung: chu mong van con cho o giua de keo di chuyen
        if selected and x2-x>=30 and y2-y>=12:
            for sx,sy,cx,cy in ((-1,-1,x,y),(1,-1,x2,y),(-1,1,x,y2)):
                if abs(px-cx)<=r and abs(py-cy)<=r:return (sx,sy)
        return False
    def p_motion(self,e):
        if self.__dict__.get("_pen_pts") is not None:self._pen_motion(e);return
        if self.__dict__.get("_track_pick") is not None:
            if self._track_pick[1] is not None:self._track_drag(e)
            return
        if self.drag and self.drag[0]=="vclip":self._vclip_drag(e);return
        if self.drag and self.drag[0]=="rot":                       # keo nut ⟳: xoay chu quanh tam (hut ve 0 / ±90 / 180)
            if self._export_lock(say=False):self.drag=None;return
            (cx,cy),j=self.drag[1],self.drag[2]
            if not (0<=j<len(self.p["layers"])):return
            ang=math.degrees(math.atan2(-(e.x-cx),e.y-cy))
            for snap in (-180,-90,0,90,180):
                if abs(ang-snap)<4:ang=snap
            if ang<=-180:ang+=360
            self.drag_checkpoint(None);l=self.p["layers"][j];x_=dict(core.txs(l))
            if abs(ang)<.5:x_.pop("rot",None)
            else:x_["rot"]=round(ang,1)
            if x_:l["txs"]=x_
            else:l.pop("txs",None)
            self.message.set("Xoay %g°"%round(ang));self.draw();return
        if not self.drag or self.drag[0]!="view":return
        if self._export_lock(say=False):self.drag=None;return
        _,x,y,orig,resize=self.drag;_,_,w,h=self.geom()
        dx=(e.x-x)/w;dy=(e.y-y)/h
        first=not self.__dict__.get("drag_recorded",False)
        if first and max(abs(e.x-x),abs(e.y-y))<3:return                  # rung tay khi bam: chua phai keo
        self.drag_checkpoint(orig);r=self.current()
        if isinstance(resize,tuple) and resize[0]=="width":
            side=resize[1]
            base=core.wrap_width(orig) or self._view_ext[0]
            new=core.clamp(base+side*dx*.65,.06,1.5)
            r["wrap_width"]=new
            r["x"]=core.clamp(orig["x"]+side*(new-base)/2,*core.TEXT_CENTER)
            self.draw()
            return
        guides=(False,False)
        if resize:
            sx,sy=resize if isinstance(resize,tuple) else (1,1)
            if r["kind"]=="text":r["size"]=core.clamp(orig["size"]+.5*(sy*dy+sx*dx/3),.012,.28)
            else:
                r["w"]=core.clamp(orig["w"]+1.1*sx*dx,.02,1);r["h"]=core.clamp(orig["h"]+1.1*sy*dy,.02,1)
        else:
            ew,eh=getattr(self,"_view_ext",(0.,0.))                 # kich thuoc that cua hop dang keo (ti le khung): chu / anh / nhan dan / logo / video chong keo ra sat va ra ngoai mep, che mo giu trong khung
            blur=r["kind"]=="blur"
            (lox,hix),(loy,hiy)=core.center_range(ew,blur),core.center_range(eh,blur)
            nx=core.clamp(orig["x"]+dx,lox,hix);ny=core.clamp(orig["y"]+dy,loy,hiy)
            nx,ny,guides=TLm.centre_snap(nx,ny,w,h)                   # gan gan giua khung thi hut vao giua + ke vach ngoc lam (nhu CapCut) de biet da can
            r["x"]=nx;r["y"]=ny
        self._guides=guides
        link=self.__dict__.get("_link")
        if link:
            for l,ox,oy,osz in link:
                if resize:l["size"]=r["size"]
                else:l["x"]=core.clamp(ox+(r["x"]-orig["x"]),*core.TEXT_CENTER);l["y"]=core.clamp(oy+(r["y"]-orig["y"]),*core.TEXT_CENTER)
            if first:self.message.set(f"Liên kết BẬT: chỉnh vị trí / cỡ chữ cả {len(link)+1} dòng phụ đề cùng lúc. Bấm ~ (hoặc nút Liên kết) để tắt và chỉnh riêng từng dòng.")
        self.draw()
    def drag_checkpoint(self,orig):
        if not getattr(self,"drag_recorded",False):self.checkpoint();self.drag_recorded=True
    def release(self,e):
        if self.__dict__.get("_pen_pts") is not None:self._pen_release(e);return
        if self.__dict__.get("_track_pick") is not None:
            if self._track_pick[1] is not None:self._track_drag(e,True)
            return
        had=self.drag
        if had and had[0]=="tvscroll":self.drag=None;return
        below=self.__dict__.get("_cycle");self._cycle=None
        if had and had[0]=="view" and self.__dict__.get("drag_recorded"):below=self._last_pick=None      # da keo that: khong doi lop
        moved_all=bool(had and had[0]=="vclip" and self.drag_recorded and self.undo and self.p["clips"]!=self.undo[-1]["clips"])     # keo that su doi clip (khong phai keo ra roi tra ve cho cu)
        if had and had[0]=="marquee" and self._marquee_rect is not None:
            self._marquee_rect=None
            if self._group_selection:self.message.set(self._group_text())
        if had and had[0]=="clip" and self.drag_recorded and self.undo and self.p["clips"]==self.undo[-1]["clips"]:
            self.undo.pop();self.dirty=had[3]["dirty"];self.redo=had[3]["redo"]              # keo ra roi ve lai cho cu: khong de lai buoc Hoan tac rong
        if had and had[0]=="vclip" and self.drag_recorded and self.undo and self.p["clips"]==self.undo[-1]["clips"]:
            self.undo.pop();self.dirty=had[3]["dirty"];self.redo=had[3]["redo"]              # keo roi tra ve dung cho cu: khong de lai buoc Hoan tac rong
        if had and had[0]=="clip_edge" and self.drag_recorded:
            if self.undo and self.p["clips"]==self.undo[-1]["clips"]:
                self.undo.pop();self.dirty=had[3]["dirty"];self.redo=had[3]["redo"]
            else:self.message.set("Đã chỉnh mép clip. Không đổi mốc giọng hay phụ đề. Ctrl+Z để hoàn tác.")
        done=self.__dict__.get("_xform_n",0) if moved_all else 0
        if had:
            try:self._kf_sync()                             # keo / co gian xong tren khung xem: luu vao khung hinh chinh neu co
            except Exception:pass
        if below is not None and had and had[0]=="view" and below<len(self.p["layers"]):self.sel=("layers",below)
        self.drag=None;self.drag_recorded=False;self._snap_t=None;self._guides=None;self._link=None;self._xform_scope=None;self._xform_n=0;self.refresh()
        if done:self.message.set(f"Đã áp cùng thu phóng và vị trí cho thêm {done} clip. Ctrl+Z để hoàn tác một lần cả cụm. Tắt «Áp cho mọi clip» nếu chỉ muốn đổi một clip.")
    def save(self):
        p=filedialog.asksaveasfilename(parent=self,defaultextension=".autoedit.json",filetypes=[("Bản dựng AutoStudio","*.autoedit.json")])
        if p:
            try:
                target=Path(p);tmp=target.with_suffix(".tmp")
                tmp.write_text(json.dumps(self._doc(),ensure_ascii=False,indent=1),encoding="utf-8")
                os.replace(tmp,target);self.dirty=False;return True
            except Exception as e:self.err(e)
        return False
    def _doc(self):
        """Noi dung tep ban dung: ban dung + version (khong de «version» nam lai trong self.p: dict(version=1,**p) se loi). Co nhieu dong thoi gian thi kem "timelines"."""
        tabs=self.__dict__.get("tl_tabs") or [edit_tabs.new_tab(edit_tabs.BASE+" 1")]
        return edit_tabs.pack_doc(self.p,tabs,min(self.__dict__.get("tl_i",0),len(tabs)-1))
    @staticmethod
    def _check_one(d):
        if not isinstance(d,dict) or d.get("version")!=1 or d.get("size") not in core.SIZES or not all(isinstance(d.get(k),list) for k in ("audio","clips","layers")):
            raise ValueError("Bản dựng không đúng định dạng.")
    @classmethod
    def _check_doc(cls,d):
        cls._check_one(d)
        edit_tabs.check_rows(d,cls._check_one)
    def _adopt(self,d,src=None,dirty=False):
        """Dat `d` lam ban dung dang mo (bo khoa version / src cua tep, xoa lich su hoan tac) roi ve lai giao dien.
        Tep co nhieu dong thoi gian: thay ca bo tab. Tep mot dong thoi gian (ban cu, SmartCut, Tu dung): chi thay tab dang mo, cac tab khac giu nguyen."""
        many=isinstance(d,dict) and isinstance(d.get("timelines"),list)
        d,tabs,i=edit_tabs.unpack_doc(d)
        if many:
            self.tl_tabs=tabs;self.tl_i=i
        elif not self.__dict__.get("tl_tabs"):
            self.tl_tabs=tabs;self.tl_i=0
        self.on_hide()
        self.suggestions=[];self.suggest_source=None;self.frame_key=None;self.frame=None
        self.p=d;self.undo=[];self.redo=[];self.dirty=dirty;self.t=0.;self.tzoom=1.;self.tleft=0.;self.sel=None;self._group_selection=frozenset();self.src_path=src
        self.res.set(d["size"]);self.fps.set(str(d.get("fps",30)));self.refresh();self._auto_zoom();self._tl_draw()
    def _load_path(self, path):
        d=json.loads(Path(path).read_text(encoding="utf-8"))
        self._check_doc(d)
        self._adopt(d,str(path))
    # ---- tu luu / nap lai khi mo app: thoat luc dang xuat hay chua luu deu khong mat ban dung ----
    @staticmethod
    def autosave_file():
        import appinfo
        return Path(os.path.expanduser("~"))/appinfo.DATA_DIR/"edit_autosave"/"ban-dung-dang-lam.autoedit.json"
    def _archive_autosave(self,f):
        """Tep tu luu cu khong duoc nap lai (ban dung khac da vao truoc) -> cat sang edit_backups, khong ghi de mat."""
        try:
            import appinfo
            folder=Path(os.path.expanduser("~"))/appinfo.DATA_DIR/"edit_backups";folder.mkdir(parents=True,exist_ok=True)
            shutil.copy2(f,folder/time.strftime("Ban-dung-truoc-%Y%m%d-%H%M%S.autoedit.json"))
            for old in sorted(folder.glob("Ban-dung-truoc-*.autoedit.json"))[:-12]:
                try:old.unlink()
                except OSError:pass
        except Exception:pass
    def autosave_now(self):
        """Ghi ban dung dang mo ra o dia (chi khi khac lan ghi truoc). Ban dung trong (da bam «Xoa ban dung») -> xoa tep tu luu de lan sau khong nap lai. True neu da ghi."""
        try:
            f=self.autosave_file()
            if not self.has_content() and not self._other_tabs_content():
                if self.__dict__.get("_auto_ready"):
                    try:f.unlink()
                    except OSError:pass
                    self._auto_sig=None
                    self._project_write()                                    # du an trong: ghi trong (mo lai khong hien lai noi dung cu)
                return False
            sig=self._save_sig()
            if sig==self.__dict__.get("_auto_sig"):return False
            if self.__dict__.get("_auto_ready") and not self.__dict__.get("_restored") and self.__dict__.get("_auto_sig") is None and f.is_file():self._archive_autosave(f)
            f.parent.mkdir(parents=True,exist_ok=True)
            tmp=f.with_suffix(".tmp");d=self._doc();d["src"]=self.src_path
            tmp.write_text(json.dumps(d,ensure_ascii=False),encoding="utf-8");os.replace(tmp,f)
            self._auto_sig=sig;self._project_write(d);return True
        except Exception:return False
    def restore_autosave(self):
        """Mo app: lan truoc thoat khi chua luu / chua xuat xong -> nap lai ban dung tu lan tu luu cuoi (chi khi Edit dang trong)."""
        f=self.autosave_file()
        if self.has_content() or not f.is_file():return False
        d=json.loads(f.read_text(encoding="utf-8"))
        self._check_doc(d)
        if not (d["clips"] or d["audio"] or d["layers"] or any(isinstance(r,dict) and edit_tabs.has_content(r.get("p")) for r in d.get("timelines") or ())):return False
        self._adopt(d,d.get("src"),dirty=True)
        self._restored=True;self._auto_sig=self._save_sig()
        self.message.set("Đã mở lại bản dựng đang làm dở lần trước (tự lưu lúc %s). Muốn bỏ thì bấm «✕ Xóa bản dựng»."%time.strftime("%H:%M %d/%m",time.localtime(f.stat().st_mtime)))
        return True
    def _autosave_start(self):
        try:self.restore_autosave()
        except Exception:pass
        self._auto_ready=True
        try:
            prj=self.__dict__.get("projects")
            if prj is not None:
                prj.ensure();self._project_write();self.proj_bar.draw()
        except Exception:pass
        self._autosave_tick()
    def _autosave_tick(self):
        try:
            if not self.winfo_exists():return                                       # trang da bi huy: dung vong lap, khong ghi de tep tu luu bang ban dung cu
            self.autosave_now()
            self.after(self.AUTOSAVE_MS,self._autosave_tick)
        except tk.TclError:pass                                                     # cua so da dong
    def shutdown(self):
        """Thoat app (app.full_exit goi): luu ban dung ngay roi dung xuat / can / do sub dang chay. Lan sau mo app la ban dung con nguyen."""
        self.autosave_now()
        for ev in (self.__dict__.get("cancel"),self.__dict__.get("scan_token")):
            try:
                if ev is not None:ev.set()
            except Exception:pass
        try:self.on_hide()
        except Exception:pass

    def _blank(self):
        """Bản dựng trống (sau khi xóa thư mục của bản đang mở, tránh giữ đường dẫn tới tệp đã mất)."""
        self.on_hide()
        self.suggestions=[];self.suggest_source=None;self.frame_key=None;self.frame=None
        self.p={"clips":[],"audio":[],"layers":[],"size":next(iter(core.SIZES)),"fps":30,"source_gain":.25}
        self.undo=[];self.redo=[];self.dirty=False;self.t=0.;self.tzoom=1.;self.tleft=0.;self.sel=None;self.src_path=None
        self.res.set(self.p["size"]);self.fps.set("30");self.refresh()
    def _busy_msg(self):
        if self.rendering or self.aligning or self.scan_token is not None:
            self.err("Chờ xuất / căn / dò sub xong rồi hãy xóa.");return True
        return False
    def _delete_folder(self,folder,project=None,keep=()):
        """Xóa hẳn một thư mục bản dựng tạm sau khi hỏi. True nếu đã xóa."""
        folder=Path(folder)
        if not workdir.is_work_folder(folder):
            self.err("Thư mục này không phải bản dựng tạm do Auto Studio tạo («… (Auto Studio)» có «Ban-dung-da-can.autoedit.json»), nên không xóa.");return False
        held=workdir.originals_inside(folder,project) if project else []
        if held:
            self.err("Trong thư mục này có tệp nguồn của bản dựng (%s), không phải do máy tạo ra. Chuyển tệp đó ra ngoài rồi xóa."%Path(held[0]).name);return False
        size=workdir.fmt_size(workdir.size_of(folder))
        if not messagebox.askyesno("Xóa bản dựng tạm",f"Xóa vĩnh viễn thư mục:\n{folder}\n\n({size}: hình đã căn, từng file giọng, file trộn…)\n\nKHÔNG bị xóa: video đã xuất, video gốc, tệp SRT.\nXóa xong không khôi phục được và không mở lại bản dựng này được.",icon="warning",default="no",parent=self):return False
        cur=workdir.find(self.src_path)
        if cur is not None and cur==folder.resolve():self._blank()
        else:self.on_hide()
        try:n,freed,kept=workdir.delete(folder,keep)
        except Exception as e:
            self.err(e);return False
        self.message.set(f"Đã xóa bản dựng tạm: {n} tệp, giải phóng {workdir.fmt_size(freed)}."+(f" Giữ lại {kept} tệp xuất ra." if kept else ""))
        return True
    def delete_open_work(self):
        if self._busy_msg():return
        wd=workdir.find(self.src_path)
        if wd is None:
            return self.err("Bản dựng đang mở không nằm trong thư mục tạm của «Tạo giọng, tự căn → Edit» (hoặc chưa lưu ra tệp), nên không có gì để xóa.\nDùng «Chọn bản dựng khác để xóa…» nếu muốn xóa thư mục «… (Auto Studio)» cũ.")
        self._delete_folder(wd,self.p)
    def delete_other_work(self):
        if self._busy_msg():return
        cur=workdir.find(self.src_path)
        init=str(cur.parent) if cur else str(Path.home())
        d=filedialog.askdirectory(parent=self,initialdir=init,title="Chọn thư mục «… (Auto Studio)» cần xóa")
        if not d:return
        if not workdir.is_work_folder(d):
            n=0
            try:n=sum(1 for x in Path(d).iterdir() if x.is_dir() and workdir.is_work_folder(x))
            except OSError:pass
            return self.err("Thư mục này không phải bản dựng tạm."+(f"\nBên trong có {n} thư mục bản dựng tạm: hãy mở vào và chọn đúng một thư mục «… (Auto Studio)»." if n else "\nChọn đúng thư mục «… (Auto Studio)» do Tạo giọng, tự căn → Edit tạo ra."))
        proj=None
        try:
            f=Path(d)/workdir.DRAFT
            if f.is_file():proj=json.loads(f.read_text(encoding="utf-8"))
        except Exception:proj=None
        self._delete_folder(d,proj)

    def open_aligned_draft(self, path):
        if self.rendering or self.aligning or self.scan_token or (self.dirty and not messagebox.askyesno(
                "Bản dựng chưa lưu", "Mở bản vừa căn và bỏ thay đổi chưa lưu của bản đang mở?\nBấm Không nếu muốn lưu bản cũ trước.", parent=self)):
            self.message.set("Bản dựng đã căn được lưu riêng: "+str(path))
            return False
        try:
            self._load_path(path)
            self.message.set("Đã mở video, giọng và phụ đề đã căn. Chỉnh tiếp hoặc bấm Xuất MP4.")
            return True
        except Exception as e:
            self.err(e)
            return False

    def load(self):
        if self.rendering or self.aligning or self.scan_token:
            return self.err("Chờ xong việc đang chạy trước khi mở bản dựng khác.")
        if self.dirty and not messagebox.askyesno("Bản dựng chưa lưu","Bỏ thay đổi chưa lưu và mở bản khác?",parent=self):return
        p=self.ask_paths("Mở bản dựng",{".autoedit.json"})
        if p:
            try:self._load_path(p)
            except Exception as e:self.err(e)
    def export(self):
        if self.rendering:return
        if self.aligning:return self.err("Chờ căn audio xong trước khi xuất.")
        if self.scan_token is not None:return self.err("Chờ dò sub xong hoặc dừng dò trước khi xuất.")
        if self.suggestions:return self.err("Áp dụng hoặc bỏ đề xuất vùng mờ trước khi xuất.")
        if not self.p["clips"]:return self.err("Cần ít nhất một video hoặc ảnh nền.")
        end=core.length(self.p)
        if max((o["end"] for o in self.p["layers"]),default=0)>end+.05:
            if not messagebox.askyesno("Lớp nằm ngoài thời lượng","Một số lớp chữ/ảnh nằm sau điểm kết thúc video và âm thanh, sẽ không xuất phần đó. Tiếp tục?",parent=self):return
        try: self.ff()
        except Exception as e:return self.err(e)
        import edit_export_ui
        edit_export_ui.ExportDialog(self,copy.deepcopy(self.p),self.frame,self.t,self.run_export,default_name=self.piece_name())
    def run_export(self,dest,opts):
        if self.rendering:return
        try: ff=self.ff()
        except Exception as e:return self.err(e)
        self.on_hide()
        self.rendering=True;self.cancel=threading.Event();self.stop_btn.configure(state="normal",text="Hủy xuất");self.stop_btn.pack(side="right",padx=2)
        self._bar_show("Xuất video · "+Path(dest).name)                              # thanh tien do hien NGAY khi bam (truoc moi buoc chuan bi)
        try:self.update_idletasks()
        except tk.TclError:pass
        self.autosave_now()                                                         # chua kip xuat xong ma thoat / sap nguon: ban dung van con
        p=copy.deepcopy(core.visible_project(self.p))
        self._export_jobs=1;self.drag=None;self.drag_recorded=False;self._lock_ui();self.message.set(self.LOCK_MSG);self._lock_until=time.time()+6.
        auto="Chỉ CPU" not in str(opts.get("encoder",""))
        def work():
            try:
                res=core.render(ff,p,dest,auto,lambda s:self.q.put(("status",s)),self.cancel,opts)
                enc,sec=res[0],res[1]
                stem=os.path.splitext(dest)[0]
                extra=[os.path.basename(stem+e) for e in ("_bia.jpg",".srt",".mp3") if os.path.isfile(stem+e)]
                self.q.put(("status","Đang kiểm tra video vừa xuất (thời lượng, hình, tiếng)…"))
                try:problems=core.check_output(ff,p,dest,opts)
                except Exception as e:problems=["Không kiểm tra được tệp xuất: "+str(e).splitlines()[0]]
                self.q.put(("finish",(str(dest),enc,sec,extra,problems,list(getattr(res,"fallbacks",[])))))
            except Exception as e:self.q.put(("finish",e))
        threading.Thread(target=work,daemon=True).start()
    @staticmethod
    def open_file(path):
        if hasattr(os,"startfile"):os.startfile(path)
        else:
            import subprocess,sys
            subprocess.Popen(["open" if sys.platform=="darwin" else "xdg-open",path])
    def stop(self):
        """Huy / Dung: phan hoi NGAY tren giao dien (thanh tien do bao «Đang hủy…»), luong nen tat ffmpeg o lan doc tien do ke tiep."""
        if self.cancel:self.cancel.set()
        try:
            if self.rendering or self.aligning:
                self.stop_btn.configure(state="disabled",text="Đang hủy…")
                self.bar_pb.stop();self.bar_info.configure(text="Đang hủy…")
                self.message.set("Đang hủy…")
        except (tk.TclError,AttributeError):pass
    def is_busy(self):
        return self.rendering or self.aligning or self.scan_token is not None
    def can_close(self):
        """Dong app: LUON luu ban dung truoc (khong hoi luu, khong bi mat). Dang xuat / can / do sub: hoi co dung lai khong (khi bam «Thoat han» hop thoai thoat da hoi roi nen tu dong dong y)."""
        self.autosave_now()
        if self.rendering or self.aligning or self.scan_token is not None:
            return bool(messagebox.askyesno("Đang xuất / căn / dò sub","Thoát lúc này sẽ DỪNG việc đang chạy.\nBản dựng đã được giữ lại: mở app lên là còn nguyên (chỉ cần bấm xuất lại).\n\nVẫn thoát?",parent=self))
        return True
    def err(self,e):
        messagebox.showerror("AutoStudio Edit",str(e)[:3000],parent=self)
