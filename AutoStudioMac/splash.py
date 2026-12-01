# -*- coding: utf-8 -*-
"""Thanh LOADING cua Auto Studio.
 - Splash:  man hinh khoi dong co thanh tien do (hien NGAY khi bam mo chuong trinh, truoc ca luc nap thu vien, de khong con cua so trang tinh);
            dung 2 giai doan: (1) Splash(None) = cua so rieng luc con dang nap thu vien, (2) Splash(root) = hop noi ngay tren cua so chinh luc dung giao dien.
 - Overlay: tam che «Dang tai…» + thanh chay phu len mot khung (vd luc mo tab Dich lan dau, luc tai danh sach model) - dong lai la xong.
Chi dung tkinter co san (khong import theme / PIL de hien ra that nhanh). MOI LOI trong file nay deu duoc nuot: loading hong thi chuong trinh van phai mo binh thuong."""
import tkinter as tk
import osx

BG, PANEL, BORDER, ACCENT, TEXT, MUTED = "#0c0e13", "#151821", "#262b38", "#5f74ff", "#e9ecf5", "#8b93a8"


# Thanh chay DOI MAU: dai mau chay lien tuc qua lai cac sac xanh cham -> tim -> hong -> cam -> xanh ngoc (khong con 1 mau don dieu).
STOPS = ["#5f74ff", "#9b6bff", "#f0589c", "#ffa94d", "#3bd6ff", "#5f74ff"]


def _rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


_STOPS = [_rgb(c) for c in STOPS]


def _rgb_of(t):
    t = (t % 1.0) * (len(_STOPS) - 1)
    i = int(t)
    f = t - i
    a, b = _STOPS[i], _STOPS[min(i + 1, len(_STOPS) - 1)]
    return tuple(a[k] + (b[k] - a[k]) * f for k in range(3))


def color_at(t):
    """Mau tren dai mau tuan hoan tai vi tri t (so thuc, tuan hoan chu ky 1)."""
    t = (t % 1.0) * (len(_STOPS) - 1)
    i = int(t)
    f = t - i
    a, b = _STOPS[i], _STOPS[min(i + 1, len(_STOPS) - 1)]
    return "#%02x%02x%02x" % tuple(int(a[k] + (b[k] - a[k]) * f) for k in range(3))


def _hex(c):
    return "#%02x%02x%02x" % (int(c[0]), int(c[1]), int(c[2]))


def _mix(a, b, t):
    """Tron 2 mau (tuple RGB): t=0 -> a, t=1 -> b."""
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def _cap(x, y, h, r, x0, left):
    """Do phu (0..1) cua mot goc bo tron ban kinh r: cot x, hang y, canh bo tron o x0 (left=True: goc trai, False: goc phai)."""
    cx = x0 + r if left else x0 - r
    d = ((cx - (x + 0.5)) ** 2 + (y + 0.5 - h / 2.0) ** 2) ** 0.5
    return max(0.0, min(1.0, r - d + 0.5))


class Bar(tk.Canvas):
    """Thanh tien do DAY, BO TRON hai dau, TO MAU CHUYEN DAN (gradient chay lien tuc). set(pct) = co phan tram (chi tang); run() = doan sang chay qua lai khi chua biet bao lau; stop() thoat run.
    Mau tu doi theo thoi gian khi event loop dang chay; luc dang nap nang (chua co event loop) thi doi mau moi lan set(). Ve bang anh (PhotoImage) co khu rang cua o goc bo."""
    TICK = 40

    def __init__(self, master, width=300, height=12, bg=BORDER, outer=None, **kw):
        outer = outer or master.cget("bg")
        super().__init__(master, width=width, height=height, bg=outer, highlightthickness=0, bd=0, **kw)
        self.w, self.h = int(width), int(height)
        self.r = self.h / 2.0
        self._outer = tuple(v // 256 for v in self.winfo_rgb(outer))
        self._trough = tuple(v // 256 for v in self.winfo_rgb(bg))
        self.img = tk.PhotoImage(master=self, width=self.w, height=self.h)
        self.create_image(0, 0, anchor="nw", image=self.img)
        self.pct, self.phase, self._mode, self._x, self._dir, self._job = 0.0, 0.0, "pct", 0, 1, None
        self.show_pct = False
        self._txt = None
        self._paint()
        self._job = self.after(self.TICK, self._tick)

    def _label(self):
        """Chu «NN%» ngay giua thanh (chi khi show_pct)."""
        if not self.show_pct:
            return
        t = "%d%%" % int(self.pct)
        if self._txt is None:
            self._txt = self.create_text(self.w / 2.0, self.h / 2.0, text=t, fill="#ffffff", font=(osx.UI, max(9, int(self.h * 0.52)), "bold"))
        else:
            self.itemconfigure(self._txt, text=t)
            self.tag_raise(self._txt)

    def _seg(self):
        return max(60, self.w // 3)

    def _paint(self):
        w, h, r = self.w, self.h, self.r
        try:
            if self._mode == "run":
                x0, x1 = float(self._x), float(self._x + self._seg())
            else:
                x0, x1 = 0.0, w * self.pct / 100.0
            tr = self._trough
            grad = [None] * w
            base = [None] * w
            for x in range(w):
                if x0 <= x + 0.5 < x1:
                    grad[x] = _rgb_of(x / float(w) + self.phase)
                    base[x] = grad[x]
                else:
                    base[x] = tr
            re = min(r, (x1 - x0) / 2.0)
            n = int(r) + 2
            rows = []
            for y in range(h):
                row = list(base)
                if x1 - x0 >= 2:                                   # dau thanh mau bo tron (canh trai o che do chay, canh phai luon luon)
                    for x in range(max(0, int(x1) - n), min(w, int(x1) + 1)):
                        if grad[x] is not None:
                            row[x] = _mix(tr, grad[x], _cap(x, y, h, re, x1, False))
                    if self._mode == "run":
                        for x in range(max(0, int(x0)), min(w, int(x0) + n + 1)):
                            if grad[x] is not None:
                                row[x] = _mix(tr, grad[x], _cap(x, y, h, re, x0, True))
                for x in range(0, min(w, n)):                      # 2 dau cua duong dan bo tron, hoa lan voi mau nen ngoai
                    row[x] = _mix(self._outer, row[x], _cap(x, y, h, r, 0.0, True))
                for x in range(max(0, w - n), w):
                    row[x] = _mix(self._outer, row[x], _cap(x, y, h, r, float(w), False))
                rows.append("{" + " ".join(_hex(c) for c in row) + "}")
            self.img.put(" ".join(rows), to=(0, 0))
            self._label()
        except tk.TclError:
            pass

    def _tick(self):
        try:
            self.phase = (self.phase + 0.012) % 1.0
            if self._mode == "run":
                seg, step = self._seg(), max(5, self.w // 45)
                self._x += self._dir * step
                if self._x + seg >= self.w:
                    self._x, self._dir = self.w - seg, -1
                elif self._x <= 0:
                    self._x, self._dir = 0, 1
            if self.winfo_ismapped():                                  # an roi (vd o Model luc khong tai) thi khong ve de nhe may
                self._paint()
            self._job = self.after(self.TICK, self._tick)
        except Exception:
            self._job = None

    def set(self, pct):
        """Dat tien do 0..100 (chi tang, khong lui) va doi mau mot nhip (de thay no 'song' ca khi chua co event loop)."""
        self._mode = "pct"
        self.pct = max(self.pct, min(100.0, float(pct)))
        self.phase = (self.phase + 0.07) % 1.0
        self._paint()

    def run(self):
        self._mode = "run"

    def stop(self):
        self._mode = "pct"

    def destroy(self):
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
            self._job = None
        super().destroy()


class Splash:
    """Man hinh khoi dong. master=None -> cua so tk.Tk rieng (giai doan nap thu vien); master=<cua so chinh> -> tk.Toplevel (giai doan dung giao dien).
    step(pct, text) cap nhat thanh + dong chu va ve lai NGAY (goi giua cac buoc nang). close() dong. ok=False neu khong dung duoc (khong co man hinh...)."""
    W, H = 620, 230

    def __init__(self, master=None, name="Auto Studio", version="", text="Đang khởi động…"):
        self.ok, self.win, self.own_root = False, None, master is None
        try:
            w = tk.Tk() if master is None else tk.Toplevel(master)
            self.win = w
            w.withdraw()
            w.overrideredirect(True)
            w.configure(bg=BORDER)
            try:
                w.attributes("-topmost", True)
            except Exception:
                pass
            k = 1.0
            try:
                k = max(1.0, min(3.0, w.winfo_fpixels("1i") / 96.0))
            except Exception:
                pass
            W, H = int(self.W * k), int(self.H * k)
            inner = tk.Frame(w, bg=PANEL)
            inner.pack(fill="both", expand=True, padx=1, pady=1)
            tk.Label(inner, text=name, bg=PANEL, fg=TEXT, font=(osx.UI, 28, "bold")).pack(anchor="w", padx=int(34 * k), pady=(int(28 * k), 0))
            tk.Label(inner, text=("v" + version) if version else "", bg=PANEL, fg=MUTED, font=(osx.UI, 11)).pack(anchor="w", padx=int(37 * k))
            self.bar = Bar(inner, width=W - int(68 * k), height=int(28 * k), outer=PANEL)
            self.bar.show_pct = True
            self.bar.pack(anchor="w", padx=int(34 * k), pady=(int(26 * k), int(12 * k)))
            self.lb = tk.Label(inner, text=text, bg=PANEL, fg=MUTED, font=(osx.UI, 11), anchor="w")
            self.lb.pack(fill="x", padx=int(34 * k))
            sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
            w.geometry("%dx%d+%d+%d" % (W, H, (sw - W) // 2, (sh - H) // 2 - int(40 * k)))
            w.deiconify()
            w.update()
            self.ok = True
        except Exception:
            self.ok = False
            self.close()

    def step(self, pct, text=None):
        if not self.ok:
            return
        try:
            self.bar.set(pct)
            if text is not None:
                self.lb.configure(text=text)
            self.win.update()
        except Exception:
            self.ok = False

    def close(self):
        w, self.win, self.ok = self.win, None, False
        if w is None:
            return
        try:
            w.destroy()
        except Exception:
            pass


class Overlay:
    """Tam che «Dang tai…» + thanh chay phu len `parent` (place kin khung). Dung:  ov = Overlay(frame, 'Đang tải tab…'); ... ov.close()
    Khi event loop chua chay (dang dung giao dien) thi chi ve 1 khung hinh tinh; khi dang chay binh thuong (vd cho tai model) thanh tu chay."""

    def __init__(self, parent, text="Đang tải…", bg=None):
        self.fr = None
        try:
            bg = bg or parent.cget("bg")
            self.fr = tk.Frame(parent, bg=bg)
            box = tk.Frame(self.fr, bg=bg)
            box.place(relx=0.5, rely=0.42, anchor="center")
            self.lb = tk.Label(box, text=text, bg=bg, fg=TEXT, font=(osx.UI, 12))
            self.lb.pack()
            self.bar = Bar(box, width=420, height=18, bg=BORDER)
            self.bar.pack(pady=(12, 0))
            self.bar.run()
            self.fr.place(x=0, y=0, relwidth=1, relheight=1)
            self.fr.lift()
            self.fr.update_idletasks()
            parent.update_idletasks()
        except Exception:
            self.close()

    def text(self, s):
        try:
            self.lb.configure(text=s)
            self.fr.update_idletasks()
        except Exception:
            pass

    def close(self):
        fr, self.fr = self.fr, None
        if fr is None:
            return
        try:
            self.bar.stop()
        except Exception:
            pass
        try:
            fr.destroy()
        except Exception:
            pass


class Inline:
    """Chi bao «dang tai» NHO canh mot nut / o (vd canh o Model): mot dong chu + thanh chay ngan. show(text) / hide(). pack vao `parent` theo side."""

    def __init__(self, parent, bg, fg=MUTED, font=(osx.UI, 9), width=140):
        self.fr = tk.Frame(parent, bg=bg)
        self.lb = tk.Label(self.fr, text="", bg=bg, fg=fg, font=font)
        self.lb.pack(side="left", padx=(0, 8))
        self.bar = Bar(self.fr, width=width, height=14, outer=bg)
        self.bar.pack(side="left")
        self.shown = False

    def show(self, text, **pack):
        try:
            self.lb.configure(text=text)
            if not self.shown:
                self.fr.pack(**(pack or {"side": "left", "padx": (12, 0)}))
                self.shown = True
            self.bar.run()
        except Exception:
            pass

    def hide(self):
        try:
            self.bar.stop()
            if self.shown:
                self.fr.pack_forget()
                self.shown = False
        except Exception:
            pass

