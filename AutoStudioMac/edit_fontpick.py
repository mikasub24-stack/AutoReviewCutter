"""O chon font kieu CapCut cho bang thuoc tinh cua Edit: bam THANG vao o la hien danh sach (khong mui ten), co o tim kiem, moi font ve bang chinh no, dau ✓ o font dang dung, bam vao font nao la chon font do."""
import unicodedata
import tkinter as tk
from tkinter import font as tkfont, ttk

from PIL import Image, ImageDraw, ImageFont, ImageTk

import osx
import theme as T

ROW_H = 34
VISIBLE = 9
LIST_W = 300
CHIPS = (("all", "Tất cả"), ("bundled", "Đi kèm"), ("system", "Máy tính"))


def fold(text):
    """Bo dau tieng Viet + khong phan biet hoa thuong, de go 'viet' van tim ra 'Việt'."""
    t = unicodedata.normalize("NFD", str(text).replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in t if unicodedata.category(c) != "Mn").casefold()


def clean_names(names, current=""):
    """Bo trung, bo ten phong doc (bat dau bang @, cua Windows), giu thu tu; font dang dung ma khong co trong may van duoc liet ke de con thay dau ✓."""
    seen, out = set(), []
    for n in list(names) + ([current] if current else []):
        n = str(n).strip()
        if n and not n.startswith("@") and n not in seen:
            seen.add(n)
            out.append(n)
    # Keep a locally installed Cafeta next to Bangers, without bundling it
    # or inserting an unavailable font into the list.
    cafeta=next((n for n in out if n.casefold()=="utm cafeta"),None)
    bangers=next((n for n in out if n.casefold()=="bangers"),None)
    if cafeta and bangers:
        out.remove(cafeta)
        out.insert(out.index(bangers)+1,cafeta)
    return out


def filter_names(names, query="", kind="all", bundled=()):
    """kind: all | bundled (font di kem app) | system (font cua may). Moi tu trong o tim deu phai co trong ten font."""
    bundled = set(bundled)
    words = fold(query).split()
    out = []
    for n in names:
        if kind == "bundled" and n not in bundled:
            continue
        if kind == "system" and n in bundled:
            continue
        f = fold(n)
        if all(w in f for w in words):
            out.append(n)
    return out


def drop_position(fx, fy, fw, fh, dw, dh, sw, sh):
    """Goc tren trai cua danh sach: ngay duoi o chon (fx, fy, fw, fh); khong du cho phia duoi thi len phia tren; luon nam tron trong man hinh sw x sh."""
    x = min(max(0, fx), max(0, sw - dw))
    y = fy + fh + 2
    if y + dh > sh:
        up = fy - dh - 2
        y = up if up >= 0 else max(0, sh - dh)
    return int(x), int(y)


def first_row(count, index, rows=VISIBLE):
    """Dong tren cung can hien de dong `index` nam gan giua danh sach (khong vuot cuoi danh sach)."""
    if count <= rows or index < 0:
        return 0
    return max(0, min(index - rows // 2, count - rows))


class FontPicker(tk.Frame):
    """O hien ten font dang chon; bam vao la mo danh sach. var: tk.StringVar giu ten font; command(): goi sau khi chon."""

    def __init__(self, parent, var, names, files=None, command=None):
        super().__init__(parent, bg=T.INPUT, highlightthickness=1, highlightbackground=T.BORDER, highlightcolor=T.ACCENT, takefocus=True, cursor="hand2")
        self.var, self.names, self.files, self.command = var, list(names), dict(files or {}), command
        self.pop = None
        self.items, self.top, self.hover, self.kind = [], 0, -1, "all"
        self._images, self._fonts = {}, {}
        self.label = tk.Label(self, textvariable=var, bg=T.INPUT, fg=T.TEXT, font=T.FONT, anchor="w", padx=6, pady=3, cursor="hand2")
        self.label.pack(fill="x")
        for w in (self, self.label):
            w.bind("<Button-1>", self.open)
            w.bind("<Enter>", lambda e: self.configure(highlightbackground=T.BORDER_HI))
            w.bind("<Leave>", lambda e: self.configure(highlightbackground=T.BORDER))
        for key in ("<Return>", "<space>", "<Down>"):
            self.bind(key, self.open)

    # ---- danh sach
    def _names(self):
        return clean_names(self.names, self.var.get())

    def open(self, event=None):
        if self.pop is not None:
            self.close()
            return "break"
        top = self.pop = tk.Toplevel(self)
        top.withdraw()
        top.overrideredirect(True)
        top.configure(bg=T.BORDER_HI)
        body = tk.Frame(top, bg=T.PANEL2)
        body.pack(fill="both", expand=True, padx=1, pady=1)
        bar = tk.Frame(body, bg=T.INPUT, highlightthickness=1, highlightbackground=T.BORDER, highlightcolor=T.ACCENT)
        bar.pack(fill="x", padx=8, pady=(8, 6))
        tk.Label(bar, text="⌕", bg=T.INPUT, fg=T.MUTED, font=(osx.UI, 12)).pack(side="left", padx=(7, 0))
        self.query = tk.StringVar(top)
        self.search = tk.Entry(bar, textvariable=self.query, bg=T.INPUT, fg=T.TEXT, insertbackground=T.TEXT, relief="flat", font=T.FONT, highlightthickness=0,
                               selectbackground=T.ACCENT, selectforeground="#ffffff")
        self.search.pack(side="left", fill="x", expand=True, padx=(4, 6), ipady=5)
        self.hint = tk.Label(bar, text="Tìm font…", bg=T.INPUT, fg=T.DIM, font=T.FONT, cursor="xterm")
        self.hint.place(in_=self.search, x=2, rely=.5, anchor="w")
        self.hint.bind("<Button-1>", lambda e: self.search.focus_set())
        chips = tk.Frame(body, bg=T.PANEL2)
        chips.pack(fill="x", padx=8, pady=(0, 6))
        self.chips = {}
        for key, text in CHIPS:
            chip = tk.Label(chips, text=text, font=T.FONTS, padx=11, pady=3, cursor="hand2")
            chip.pack(side="left", padx=(0, 6))
            chip.bind("<Button-1>", lambda e, k=key: self.set_kind(k))
            self.chips[key] = chip
        wrap = tk.Frame(body, bg=T.PANEL2)
        wrap.pack(fill="both", expand=True, padx=(4, 4), pady=(0, 6))
        width = max(LIST_W, self.winfo_width())
        self.cv = tk.Canvas(wrap, bg=T.PANEL2, highlightthickness=0, bd=0, width=width, height=ROW_H * VISIBLE, cursor="hand2")
        self.sb = T.RoundScroll(wrap, command=self._scroll_cmd)
        self.sb.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True)
        self.cv.bind("<Motion>", self._motion)
        self.cv.bind("<Leave>", lambda e: self._set_hover(-1))
        self.cv.bind("<ButtonPress-1>", self._press)
        self.cv.bind("<B1-Motion>", self._pull)          # giu chuot keo de cuon danh sach; bam (khong keo) moi chon
        self.cv.bind("<ButtonRelease-1>", self._click)
        for w in (self.cv, self.search, top):
            for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                w.bind(ev, self._wheel)
        self.search.bind("<Down>", lambda e: self._key_move(1))
        self.search.bind("<Up>", lambda e: self._key_move(-1))
        self.search.bind("<Return>", lambda e: self._key_pick())
        self.search.bind("<KP_Enter>", lambda e: self._key_pick())
        top.bind("<Escape>", lambda e: self.close())
        top.bind("<ButtonPress-1>", self._maybe_outside, add="+")
        self.query.trace_add("write", lambda *a: self._refilter(True))
        self._paint_chips()
        self._refilter(False)
        cur = self.var.get()
        self.hover = self.items.index(cur) if cur in self.items else 0
        self.top = first_row(len(self.items), self.hover)
        top.update_idletasks()
        x, y = drop_position(self.winfo_rootx(), self.winfo_rooty(), self.winfo_width(), self.winfo_height(), top.winfo_reqwidth(), top.winfo_reqheight(),
                             top.winfo_screenwidth(), top.winfo_screenheight())
        top.geometry("+%d+%d" % (x, y))
        top.deiconify()
        top.lift()
        try:
            top.update()
            top.grab_set()
        except tk.TclError:
            pass
        self._draw()
        self.search.focus_force()
        return "break"

    def close(self, event=None):
        top, self.pop = self.pop, None
        if top is None:
            return
        try:
            top.grab_release()
        except tk.TclError:
            pass
        try:
            top.destroy()
        except tk.TclError:
            pass
        self._images.clear()
        try:
            self.focus_set()
        except tk.TclError:
            pass

    def pick(self, name):
        self.var.set(name)
        self.close()
        if self.command:
            self.command()

    # ---- loc / chip
    def set_kind(self, kind):
        self.kind = kind
        self._paint_chips()
        self._refilter(True)

    def _paint_chips(self):
        for key, chip in self.chips.items():
            on = key == self.kind
            chip.configure(bg=T.SOFT_B if on else T.PANEL, fg=T.TEXT if on else T.MUTED)

    def _refilter(self, reset):
        text = self.query.get()
        self.items = filter_names(self._names(), text, self.kind, self.files)
        try:
            if text:
                self.hint.place_forget()
            else:
                self.hint.place(in_=self.search, x=2, rely=.5, anchor="w")
        except tk.TclError:
            pass
        if reset:
            self.top, self.hover = 0, (0 if self.items else -1)
            self._draw()

    # ---- ve
    def _sample(self, name, x, y):
        path = self.files.get(name)
        if path:
            img = self._images.get(name)
            if img is None:
                img = self._images[name] = self._render(name, path)
            if img is not None:
                self.cv.create_image(x, y, image=img, anchor="w")
                return
        f = self._fonts.get(name)
        if f is None:
            if len(self._fonts) > 150:
                self._fonts.clear()
            try:
                f = tkfont.Font(root=self, family=name, size=13)
            except tk.TclError:
                f = tkfont.Font(root=self, size=13)
            self._fonts[name] = f
        self.cv.create_text(x, y, text=name, anchor="w", fill=T.TEXT, font=f)

    def _render(self, name, path):
        """Font di kem la tep .ttf chua cai vao he dieu hanh nen Tk khong dung truc tiep duoc: ve mau chu bang PIL."""
        try:
            face = ImageFont.truetype(str(path), 19)
            im = Image.new("RGBA", (LIST_W, ROW_H), (0, 0, 0, 0))
            ImageDraw.Draw(im).text((0, ROW_H / 2), name, font=face, fill=T.TEXT, anchor="lm")
            return ImageTk.PhotoImage(im)
        except Exception:
            return None

    def _draw(self):
        cv = self.__dict__.get("cv")
        if cv is None or self.pop is None:
            return
        try:
            cv.delete("all")
            width = cv.winfo_width() or LIST_W
            n = len(self.items)
            if not n:
                cv.create_text(width / 2, 46, text="Không có font nào khớp", fill=T.MUTED, font=T.FONT)
                self.sb.set(0, 1)
                return
            self.top = max(0, min(self.top, max(0, n - VISIBLE)))
            cur = self.var.get()
            for r in range(VISIBLE):
                i = self.top + r
                if i >= n:
                    break
                name, y0 = self.items[i], r * ROW_H
                if i == self.hover:
                    T.rrect(cv, 3, y0 + 1, width - 3, y0 + ROW_H - 1, 6, fill=T.mix(T.PANEL2, "#ffffff", .08), outline="")
                if name == cur:
                    cv.create_text(17, y0 + ROW_H / 2, text="✓", fill=T.ACCENT_H, font=(osx.UI, 12, "bold"))
                self._sample(name, 36, y0 + ROW_H / 2)
            self.sb.set(self.top / n, min(1.0, (self.top + VISIBLE) / n))
        except tk.TclError:
            pass

    # ---- chuot / ban phim
    def _row_at(self, y):
        i = self.top + int(y // ROW_H)
        return i if 0 <= i < len(self.items) and 0 <= y < ROW_H * VISIBLE else -1

    def _set_hover(self, i):
        if i != self.hover:
            self.hover = i
            self._draw()

    def _motion(self, e):
        self._set_hover(self._row_at(e.y))

    def _press(self, e):
        self._held = [e.y, self.top, False]
        return "break"

    def _pull(self, e):
        held = self.__dict__.get("_held")
        if not held or (not held[2] and abs(e.y - held[0]) < 6):
            return "break"
        held[2] = True
        self._scroll(held[1] - round((e.y - held[0]) / ROW_H) - self.top)
        return "break"

    def _click(self, e):
        held, self._held = self.__dict__.get("_held"), None
        if not held or held[2]:
            return "break"
        i = self._row_at(e.y)
        if i >= 0:
            self.pick(self.items[i])
        return "break"

    def _wheel(self, e):
        step = -1 if (getattr(e, "delta", 0) > 0 or getattr(e, "num", 0) == 4) else 1
        self._scroll(step * 3)
        return "break"

    def _scroll(self, rows):
        n = len(self.items)
        top = max(0, min(self.top + rows, max(0, n - VISIBLE)))
        if top != self.top:
            self.top = top
            self._draw()

    def _scroll_cmd(self, *args):
        n = len(self.items)
        if args and args[0] == "moveto":
            self.top = int(round(float(args[1]) * n))
            self._scroll(0)
            self._draw()
        elif args and args[0] == "scroll":
            self._scroll(int(args[1]) * (VISIBLE - 1 if args[2] == "pages" else 1))

    def _key_move(self, step):
        if not self.items:
            return "break"
        i = max(0, min(len(self.items) - 1, (self.hover if self.hover >= 0 else -1) + step))
        self.hover = i
        if i < self.top:
            self.top = i
        elif i >= self.top + VISIBLE:
            self.top = i - VISIBLE + 1
        self._draw()
        return "break"

    def _key_pick(self):
        if self.items:
            self.pick(self.items[self.hover if 0 <= self.hover < len(self.items) else 0])
        return "break"

    def _maybe_outside(self, e):
        top = self.pop
        if top is None:
            return
        try:
            x0, y0 = top.winfo_rootx(), top.winfo_rooty()
            inside = x0 <= e.x_root < x0 + top.winfo_width() and y0 <= e.y_root < y0 + top.winfo_height()
        except tk.TclError:
            return
        if not inside:
            self.close()
