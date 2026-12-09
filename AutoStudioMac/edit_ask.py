"""Hop thoai nhap chu / so cua trang Edit: RONG, dung mau giao dien va LUON nam giua cua so ung dung (khong troi ra goc man hinh hay ra ngoai app).
Thay simpledialog.askstring / askfloat cua Tk (hop nho xiu, o nhap hep, dat lung tung theo he dieu hanh). Cac hop thoai nho khac cua Edit goi place_over_app()."""
import tkinter as tk

import osx
import theme as T

MARGIN = 8


def center_in(dw, dh, bx, by, bw, bh, sw, sh, margin=MARGIN):
    """(x, y) goc tren trai de hop dw x dh nam GIUA cua so ung dung (goc bx,by kich thuoc bw x bh) va nam tron trong cua so do; neu hop lon hon cua so
    thi dinh vao goc tren trai cua so. Luon nam tron trong man hinh sw x sh."""
    x = bx + (bw - dw) // 2
    y = by + (bh - dh) // 2
    if bw >= dw + 2 * margin:
        x = max(bx + margin, min(x, bx + bw - dw - margin))
    else:
        x = bx
    if bh >= dh + 2 * margin:
        y = max(by + margin, min(y, by + bh - dh - margin))
    else:
        y = by
    x = max(0, min(x, max(0, sw - dw)))
    y = max(0, min(y, max(0, sh - dh)))
    return int(x), int(y)


def parse_number(text, lo=None, hi=None):
    """'0,5' / ' 0.5 ' -> 0.5. Khong phai so hoac ngoai [lo, hi] thi ValueError kem cau bao loi bang tieng Viet."""
    try:
        v = float(str(text).strip().replace(",", "."))
    except ValueError:
        raise ValueError("Nhập một số.")
    if v != v or v in (float("inf"), float("-inf")):
        raise ValueError("Nhập một số.")
    if lo is not None and v < lo or hi is not None and v > hi:
        if lo is not None and hi is not None:
            raise ValueError("Nhập số từ %g đến %g." % (lo, hi))
        raise ValueError("Nhập số %s %g." % ("từ" if lo is not None else "tối đa", lo if lo is not None else hi))
    return v


def place_over_app(top, parent):
    """Dat cua so con `top` vao GIUA cua so ung dung chua `parent` (goi sau khi da dung xong noi dung). Loi Tk thi bo qua, giu vi tri mac dinh."""
    try:
        app = parent.winfo_toplevel()
        top.update_idletasks()
        x, y = center_in(top.winfo_reqwidth(), top.winfo_reqheight(), app.winfo_rootx(), app.winfo_rooty(), app.winfo_width(), app.winfo_height(),
                         top.winfo_screenwidth(), top.winfo_screenheight())
        top.geometry("+%d+%d" % (x, y))
        top.lift()
    except tk.TclError:
        pass


class TextBox(tk.Text):
    """Wrapped multiline editor backed by the same StringVar as the old Entry."""
    def __init__(self,parent,var,*,rows=4,max_rows=9,width=22,font=None):
        super().__init__(parent,height=rows,width=width,wrap="word",undo=True,
                         bg=T.INPUT,fg=T.TEXT,insertbackground=T.TEXT,relief="flat",
                         highlightthickness=1,highlightbackground=T.BORDER,highlightcolor=T.ACCENT,
                         font=font or T.FONTS,padx=7,pady=5)
        self.var=var
        self._min_rows,self._max_rows=rows,max_rows
        self._fit_job=None
        self._load_var()
        self._trace=var.trace_add("write",self._load_var)
        self.bind("<<Modified>>",self._save_var)
        self.bind("<Configure>",self._queue_fit,add="+")
        self.bind("<Destroy>",self._cleanup,add="+")
        self.bind("<Tab>",lambda e:self._tab(False))
        self.bind("<Shift-Tab>",lambda e:self._tab(True))

    def value(self):
        return self.get("1.0","end-1c")

    def _load_var(self,*_):
        value=self.var.get()
        if value!=self.value():
            self.delete("1.0","end")
            if value:self.insert("1.0",value)
            self.edit_reset()
            self.yview_moveto(0)
            self.edit_modified(False)
            self._queue_fit()

    def _save_var(self,_event):
        if self.edit_modified():
            self.edit_modified(False)
            self.var.set(self.value())
            self._queue_fit()

    def _queue_fit(self,_event=None):
        if self._fit_job is None:self._fit_job=self.after_idle(self._fit)

    def _fit(self):
        self._fit_job=None
        if self.winfo_width()<=1:return
        lines=int(self.tk.call(self._w,"count","-update","-displaylines","1.0","end") or 1)
        height=min(self._max_rows,max(self._min_rows,lines))
        if int(self.cget("height"))!=height:self.configure(height=height)

    def _cleanup(self,_event):
        if self._fit_job is not None:self.after_cancel(self._fit_job)
        self.var.trace_remove("write",self._trace)

    def _tab(self,back):
        (self.tk_focusPrev() if back else self.tk_focusNext()).focus_set()
        return "break"


class Ask(tk.Toplevel):
    """Hop thoai mot o nhap (chu hoac so) + OK / Huy. .result la gia tri hoac None neu huy."""

    def __init__(self, parent, title, prompt, initial="", number=False, lo=None, hi=None, width=60, multiline=False):
        app = parent.winfo_toplevel()
        super().__init__(app)
        self.withdraw()
        self.title(title)
        self.configure(bg=T.BG)
        self.transient(app)
        self.resizable(False, False)
        self.result = None
        self._number, self._lo, self._hi = number, lo, hi
        wrap = max(380, min(640, (app.winfo_width() or 700) - 120))
        tk.Frame(self, bg=T.BG, width=wrap, height=1).pack()                                  # be rong toi thieu: hop nhap so khong bi co hep theo loi nhac ngan
        tk.Label(self, text=prompt, bg=T.BG, fg=T.TEXT, font=T.FONT, justify="left", anchor="w", wraplength=wrap).pack(fill="x", padx=18, pady=(16, 8))
        self.var = tk.StringVar(self, value="" if initial is None else (("%g" % initial) if number else str(initial)))
        self._multiline=multiline and not number
        if self._multiline:
            holder=tk.Frame(self,bg=T.BG)
            holder.pack(fill="x",padx=18,pady=(0,4))
            self.entry=TextBox(holder,self.var,rows=5,width=min(width,44),font=(osx.UI,10))
            scroll=T.RoundScroll(holder,command=self.entry.yview)
            self.entry.configure(yscrollcommand=scroll.set)
            scroll.pack(side="right",fill="y")
            self.entry.pack(side="left",fill="x",expand=True)
            tk.Label(self,text="Enter: xuống dòng   ·   Ctrl+Enter: OK",bg=T.BG,fg=T.MUTED,font=T.FONTS).pack(anchor="w",padx=18)
        else:
            self.entry = tk.Entry(self, textvariable=self.var, width=14 if number else width, bg=T.INPUT, fg=T.TEXT, insertbackground=T.TEXT, relief="flat",
                              highlightthickness=1, highlightbackground=T.BORDER, highlightcolor=T.ACCENT, font=(osx.UI, 12))
            self.entry.pack(fill="x" if not number else "none", anchor="w", padx=18, pady=(0, 4), ipady=6)
        self.note = tk.Label(self, text="", bg=T.BG, fg="#ff7a7a", font=T.FONTS, anchor="w")
        self.note.pack(fill="x", padx=18)
        row = tk.Frame(self, bg=T.BG)
        row.pack(anchor="e", padx=18, pady=(6, 14))
        self.ok_button = T.Btn(row, "OK", self.ok, kind="primary", padx=18, pady=6, font=T.FONTB)
        self.ok_button.pack(side="left", padx=4)
        self.cancel_button = T.Btn(row, "Hủy", self.cancel, kind="soft", padx=14, pady=6, font=T.FONTB)
        self.cancel_button.pack(side="left", padx=4)
        if self._multiline:
            for key in ("Return","KP_Enter"):
                self.entry.bind("<Control-"+key+">",self._submit)
        else:
            self.bind("<Return>",lambda e:self.ok())
            self.bind("<KP_Enter>",lambda e:self.ok())
        self.bind("<Escape>", lambda e: self.cancel())
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        place_over_app(self, parent)
        self.deiconify()
        try:
            self.grab_set()
        except tk.TclError:
            pass
        self.entry.focus_force()
        if self._multiline:
            self.entry.tag_add("sel","1.0","end-1c")
            self.entry.mark_set("insert","end-1c")
        else:
            self.entry.select_range(0,"end")
            self.entry.icursor("end")

    def _submit(self,_event):
        self.ok()
        return "break"

    def ok(self):
        text = self.entry.value() if self._multiline else self.var.get()
        if self._number:
            try:
                self.result = parse_number(text, self._lo, self._hi)
            except ValueError as e:
                self.note.configure(text=str(e))
                self.entry.focus_set()
                return
        else:
            if not text.strip():
                self.cancel()
                return
            self.result = text
        self._close()

    def cancel(self):
        self.result = None
        self._close()

    def _close(self):
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()


def ask_text(parent, title, prompt, initial="", width=60, multiline=False):
    """Chuoi nhap vao, hoac None neu huy / de trong."""
    d = Ask(parent, title, prompt, initial, width=width, multiline=multiline)
    parent.wait_window(d)
    return d.result


def ask_number(parent, title, prompt, initial=None, lo=None, hi=None):
    """So nhap vao (dau phay hay dau cham deu duoc), hoac None neu huy. Ngoai khoang [lo, hi] thi bao ngay trong hop thoai, khong dong."""
    d = Ask(parent, title, prompt, initial, number=True, lo=lo, hi=hi)
    parent.wait_window(d)
    return d.result
