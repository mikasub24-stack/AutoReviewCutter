"""Hop thoai «Xuat video» cua trang Edit (kieu CapCut): ten, thu muc, do phan giai, toc do bit, ma hoa, dinh dang, FPS, am thanh, tep di kem."""
import json, os, re, time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from PIL import Image, ImageTk

import edit_names
import edit_render as core
import theme as T

SETTINGS = Path(os.path.expanduser("~")) / "SmartCutData" / "edit_export.json"


def load_settings():
    try:
        d = json.loads(SETTINGS.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_settings(d):
    try:
        SETTINGS.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass


def clean_name(name):
    n = re.sub(r'[\\/:*?"<>|]+', " ", (name or "").strip()).strip(" .")
    return n


def fmt_dur(sec):
    sec = int(round(sec))
    return "%d giây" % sec if sec < 60 else "%d phút %02d giây" % (sec // 60, sec % 60)


class ExportDialog(tk.Toplevel):
    """on_ok(dest_path, opts) duoc goi khi bam Xuat va thong tin hop le."""

    def __init__(self, page, project, frame, playhead, on_ok, default_name=None):
        super().__init__(page)
        self.page, self.p, self.on_ok = page, project, on_ok
        self.playhead = playhead
        self.title("Xuất video")
        self.configure(bg=T.BG)
        self.transient(page.winfo_toplevel())
        self.resizable(False, False)
        saved = load_settings()
        o = dict(core.EXPORT_DEFAULTS)
        o.update({k: v for k, v in saved.items() if k in o})
        folder = saved.get("folder") or str(Path(os.path.expanduser("~")) / "Videos")
        has_video = bool(project.get("clips"))                       # khong co video: chi xuat duoc am thanh
        self.formats = (core.FORMATS if has_video else ()) + core.AUDIO_FORMATS
        if not has_video:
            o["fmt"] = saved.get("audio_fmt") if saved.get("audio_fmt") in core.AUDIO_FORMATS else "mp3"
        elif o["fmt"] not in core.FORMATS:
            o["fmt"] = "mp4"
        self.v = {
            "name": tk.StringVar(value=edit_names.free_name(folder, default_name, o["fmt"])
                                 if default_name else time.strftime("Edit_%Y%m%d_%H%M")),
            "folder": tk.StringVar(value=folder),
            "res": tk.StringVar(value=o["res"] if o["res"] in core.RES_SHORT else "1080P"),
            "quality": tk.StringVar(value=o["quality"] if o["quality"] in core.QUALITY else core.QUALITY[1]),
            "custom_mbps": tk.StringVar(value=str(o["custom_mbps"])),
            "codec": tk.StringVar(value=o["codec"] if o["codec"] in core.CODECS else core.CODECS[0]),
            "encoder": tk.StringVar(value=o["encoder"] if o["encoder"] in core.ENCODERS else core.ENCODERS[0]),
            "jobs": tk.StringVar(value=str(o["jobs"]) if str(o.get("jobs")) in core.JOBS_CHOICES else core.JOBS_AUTO),
            "fmt": tk.StringVar(value=o["fmt"]),
            "fps": tk.StringVar(value="%dfps" % (o["fps"] if o["fps"] in core.FPS_CHOICES else 30)),
            "audio": tk.StringVar(value=o["audio"] if o["audio"] in core.AUDIO_CHOICES else core.AUDIO_CHOICES[1]),
        }
        self.has_text = any(l.get("kind") == "text" and str(l.get("text", "")).strip() for l in project.get("layers", []))
        self.flags = {k: tk.BooleanVar(value=bool(o[k]) and (k != "srt" or self.has_text)) for k in ("cover", "srt", "mp3", "gif")}
        self.info = tk.StringVar()
        self._build(frame)
        for var in list(self.v.values()) + list(self.flags.values()):
            var.trace_add("write", lambda *a: self.refresh())
        self.refresh()
        self.update_idletasks()
        top = page.winfo_toplevel()
        x = top.winfo_rootx() + max(0, (top.winfo_width() - self.winfo_width()) // 2)
        y = top.winfo_rooty() + max(0, (top.winfo_height() - self.winfo_height()) // 3)
        self.geometry("+%d+%d" % (max(0, x), max(0, y)))
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<Return>", lambda e: self.ok())
        self.grab_set()

    # ------------------------------------------------------------ giao dien
    def _build(self, frame):
        body = tk.Frame(self, bg=T.BG)
        body.pack(fill="both", expand=True, padx=18, pady=(16, 8))
        left = tk.Frame(body, bg=T.BG)
        left.pack(side="left", anchor="n", padx=(0, 18))
        cv = tk.Canvas(left, width=270, height=270, bg=T.INPUT, highlightthickness=1, highlightbackground=T.BORDER)
        cv.pack()
        self.thumb = None
        if frame is not None:
            try:
                im = frame.copy().convert("RGB")
                im.thumbnail((266, 266), Image.LANCZOS)
                self.thumb = ImageTk.PhotoImage(im)
                cv.create_image(135, 135, image=self.thumb)
            except Exception:
                pass
        if self.thumb is None:
            cv.create_text(135, 135, text="Ảnh bìa", fill=T.MUTED, font=T.FONT)
        tk.Label(left, text="Ảnh bìa lấy tại vạch phát (%s)" % fmt_dur(self.playhead), bg=T.BG, fg=T.MUTED, font=T.FONTS, wraplength=270, justify="left").pack(anchor="w", pady=(6, 0))
        right = tk.Frame(body, bg=T.BG)
        right.pack(side="left", fill="both", expand=True)
        right.grid_columnconfigure(1, weight=1)
        r = 0

        def label(text, row, **kw):
            tk.Label(right, text=text, bg=T.BG, fg=T.MUTED, font=T.FONT, anchor="w").grid(row=row, column=0, sticky="w", padx=(0, 14), pady=4, **kw)

        def heading(text, row):
            tk.Label(right, text=text, bg=T.BG, fg=T.ACCENT, font=T.FONTB, anchor="w").grid(row=row, column=0, columnspan=3, sticky="w", pady=(10, 2))

        def combo(key, values, row, **kw):
            cb = ttk.Combobox(right, textvariable=self.v[key], values=list(values), state="readonly", width=24, **kw)
            cb.grid(row=row, column=1, columnspan=2, sticky="ew", pady=4)
            self.__dict__.setdefault("combos", {})[key] = cb
            return cb

        label("Tên", r)
        T.entry(right, self.v["name"], width=30).grid(row=r, column=1, columnspan=2, sticky="ew", pady=4, ipady=3)
        r += 1
        label("Xuất sang", r)
        T.entry(right, self.v["folder"], width=26).grid(row=r, column=1, sticky="ew", pady=4, ipady=3)
        T.Btn(right, "…", self.pick_folder, kind="soft", padx=10, pady=4, font=T.FONTB).grid(row=r, column=2, padx=(6, 0))
        r += 1
        heading("VIDEO", r)
        r += 1
        label("Độ phân giải", r)
        combo("res", core.RES_SHORT, r)
        r += 1
        label("Tốc độ bit", r)
        combo("quality", core.QUALITY, r)
        r += 1
        self.custom_row = r
        label("Mbps (tùy chỉnh)", r)
        self.custom_entry = T.entry(right, self.v["custom_mbps"], width=10)
        self.custom_entry.grid(row=r, column=1, sticky="w", pady=4, ipady=3)
        self.custom_label = right.grid_slaves(row=r, column=0)[0]
        r += 1
        label("Bộ mã hóa", r)
        combo("codec", core.CODECS, r)
        r += 1
        label("Phần cứng", r)
        combo("encoder", core.ENCODERS, r)
        r += 1
        label("Lệnh xuất song song", r)
        combo("jobs", core.JOBS_CHOICES, r)
        r += 1
        label("Định dạng", r)
        combo("fmt", self.formats, r)
        r += 1
        label("Tỷ lệ khung hình", r)
        combo("fps", ["%dfps" % f for f in core.FPS_CHOICES], r)
        r += 1
        label("Không gian màu", r)
        tk.Label(right, text="Rec. 709 SDR", bg=T.BG, fg=T.DIM if hasattr(T, "DIM") else T.MUTED, font=T.FONT, anchor="w").grid(row=r, column=1, sticky="w")
        r += 1
        heading("ÂM THANH", r)
        r += 1
        label("Âm thanh", r)
        combo("audio", core.AUDIO_CHOICES, r)
        r += 1
        heading("TỆP ĐI KÈM", r)
        r += 1
        sw = tk.Frame(right, bg=T.BG)
        sw.grid(row=r, column=0, columnspan=3, sticky="w")
        T.Switch(sw, "Lưu ảnh bìa JPG (khung ở vạch phát)", self.flags["cover"]).pack(anchor="w", pady=2)
        self.srt_switch = T.Switch(sw, "Lưu phụ đề SRT từ các lớp chữ", self.flags["srt"])
        self.srt_switch.pack(anchor="w", pady=2)
        T.Switch(sw, "Tách riêng âm thanh MP3", self.flags["mp3"]).pack(anchor="w", pady=2)
        T.Switch(sw, "Xuất thêm ảnh GIF (tối đa 60 giây đầu, cạnh dài 480)", self.flags["gif"]).pack(anchor="w", pady=2)
        if not self.has_text:
            self.srt_switch.lb.configure(fg=T.DIM if hasattr(T, "DIM") else T.MUTED)
        foot = tk.Frame(self, bg=T.PANEL, highlightbackground=T.BORDER, highlightthickness=1)
        foot.pack(fill="x", padx=0, pady=(6, 0))
        tk.Label(foot, textvariable=self.info, bg=T.PANEL, fg=T.TEXT, font=T.FONT, anchor="w").pack(side="left", padx=18, pady=12)
        T.Btn(foot, "Hủy", self.destroy, kind="soft", padx=20, pady=7, font=T.FONTB).pack(side="right", padx=(6, 18), pady=10)
        T.Btn(foot, "Xuất", self.ok, kind="primary", padx=26, pady=7, font=T.FONTB).pack(side="right", pady=10)

    def pick_folder(self):
        d = filedialog.askdirectory(parent=self, initialdir=self.v["folder"].get() or None, title="Chọn thư mục xuất")
        if d:
            self.v["folder"].set(d)

    # ------------------------------------------------------------ du lieu
    def options(self):
        try:
            mbps = float(str(self.v["custom_mbps"].get()).replace(",", "."))
        except ValueError:
            mbps = 10.0
        fps = int(re.sub(r"\D", "", self.v["fps"].get()) or 30)
        return {"res": self.v["res"].get(), "quality": self.v["quality"].get(), "custom_mbps": min(200.0, max(.5, mbps)), "codec": self.v["codec"].get(),
                "encoder": self.v["encoder"].get(), "fmt": self.v["fmt"].get(), "fps": fps, "audio": self.v["audio"].get(), "jobs": self.jobs_value(),
                "cover": self.flags["cover"].get(), "srt": self.flags["srt"].get() and self.has_text, "mp3": self.flags["mp3"].get(), "gif": self.flags["gif"].get(), "cover_t": self.playhead}

    def jobs_value(self):
        """0 = tu dong theo may; 3..6 = so lenh ban chon (chi co nghia khi xuat bang card do hoa: «Chi CPU» thi bo qua)."""
        text = str(self.v["jobs"].get())
        if text == core.JOBS_AUTO or not text.isdigit() or self.v["encoder"].get() == core.ENCODERS[1]:
            return 0
        return max(3, min(6, int(text)))

    def refresh(self):
        custom = self.v["quality"].get() == "Tùy chỉnh"
        try:
            if custom:
                self.custom_label.grid()
                self.custom_entry.grid()
            else:
                self.custom_label.grid_remove()
                self.custom_entry.grid_remove()
            o = self.options()
            sound = o["fmt"] in core.AUDIO_FORMATS
            for key in ("res", "quality", "codec", "encoder", "jobs", "fps"):
                box = self.__dict__.get("combos", {}).get(key)
                if box is not None:
                    box.configure(state="disabled" if sound else "readonly")
            if sound:
                self.info.set("Khoảng thời gian: %s  |  Chỉ xuất âm thanh (%s)" % (fmt_dur(core.length(self.p)), o["fmt"].upper()))
                return
            mb = core.est_size_mb(self.p, o)
            w, h = core.out_size(self.p, o)
            size = "%.0f MB" % mb if mb >= 10 else "%.1f MB" % mb
            if mb >= 1024:
                size = "%.1f GB" % (mb / 1024)
            self.info.set("Khoảng thời gian: %s  |  %d×%d  |  Kích thước: khoảng %s" % (fmt_dur(core.length(self.p)), w, h, size))
        except Exception:
            self.info.set("")

    def ok(self):
        name = clean_name(self.v["name"].get())
        if not name:
            messagebox.showwarning("Xuất video", "Nhập tên cho video.", parent=self)
            return
        folder = Path(self.v["folder"].get().strip() or ".")
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            messagebox.showwarning("Xuất video", "Không tạo được thư mục:\n%s" % e, parent=self)
            return
        o = self.options()
        dest = folder / (name + "." + o["fmt"])
        if dest.exists() and not messagebox.askyesno("Xuất video", "%s đã có trong thư mục này. Ghi đè?" % dest.name, parent=self):
            return
        st = dict(o)
        st["folder"] = str(folder)
        old = load_settings()
        if o["fmt"] in core.AUDIO_FORMATS:                            # nho rieng: lan xuat video sau van la mp4 / mov
            st["audio_fmt"], st["fmt"] = o["fmt"], old.get("fmt", "mp4")
        elif old.get("audio_fmt"):
            st["audio_fmt"] = old["audio_fmt"]
        if load_settings().get("frame_folder"):
            st["frame_folder"] = load_settings()["frame_folder"]
        st.pop("cover_t", None)
        save_settings(st)
        self.destroy()
        self.on_ok(dest, o)
