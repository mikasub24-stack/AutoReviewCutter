# -*- coding: utf-8 -*-
"""Phim tat trang Edit (kieu CapCut PC): xem, gan lai tu do, dat lai mac dinh. Luu o ~/AutoStudioData/edit_prefs.json (muc "keys").
Phan thuan (khong Tk): danh sach viec, to hop phim mac dinh, doi su kien phim -> chu "Ctrl+Shift+Z", tra cuu, trung phim.
Hop thoai «⌨ Phím tắt» o cuoi file (Tk nap luc mo)."""
import json
import os
from pathlib import Path

# (ma viec, ten hien thi, nhom, to hop mac dinh, pham vi)
# pham vi "canvas": chi chay khi dang bam trong khung xem / timeline (nhu truoc: phim cach o nut khac van la bam nut)
# pham vi "page": chay o bat ky dau trong trang Edit (tru khi dang go chu)
ACTIONS = (
    ("play", "Phát / dừng", "Phát lại", ("Space",), "canvas"),
    ("step_left", "Lùi nhiều khung", "Phát lại", ("Left",), "page"),
    ("step_right", "Tới nhiều khung", "Phát lại", ("Right",), "page"),
    ("step_left_1", "Lùi 1 khung", "Phát lại", ("Shift+Left",), "page"),
    ("step_right_1", "Tới 1 khung", "Phát lại", ("Shift+Right",), "page"),
    ("to_start", "Về đầu bản dựng", "Phát lại", ("C", "Home"), "page"),
    ("split", "Cắt đôi tại vạch", "Chỉnh sửa", ("S", "Ctrl+B"), "canvas"),
    ("tool_select", "Công cụ chọn", "Chỉnh sửa", ("A",), "page"),
    ("tool_blade", "Công cụ dao cắt", "Chỉnh sửa", ("B",), "page"),
    ("mark", "Đánh dấu tại vạch", "Chỉnh sửa", ("M",), "page"),
    ("cut_head", "Cắt trái (bỏ phần đầu đến vạch)", "Chỉnh sửa", ("Q",), "canvas"),
    ("cut_tail", "Cắt phải (bỏ phần cuối từ vạch)", "Chỉnh sửa", ("W",), "canvas"),
    ("flip", "Lật ngang clip", "Chỉnh sửa", ("F",), "canvas"),
    ("delete", "Xóa lớp / đoạn đang chọn", "Chỉnh sửa", ("Delete", "BackSpace"), "canvas"),
    ("undo", "Hoàn tác", "Chỉnh sửa", ("Ctrl+Z",), "canvas"),
    ("redo", "Làm lại", "Chỉnh sửa", ("Ctrl+Y", "Ctrl+Shift+Z"), "canvas"),
    ("copy", "Sao chép clip", "Chỉnh sửa", ("Ctrl+C",), "canvas"),
    ("paste", "Dán clip", "Chỉnh sửa", ("Ctrl+V",), "canvas"),
    ("copy_attrs", "Sao chép thuộc tính", "Chỉnh sửa", ("Ctrl+Shift+C",), "canvas"),
    ("paste_attrs", "Dán thuộc tính", "Chỉnh sửa", ("Ctrl+Shift+V",), "canvas"),
    ("add_text", "Thêm chữ", "Chỉnh sửa", (), "page"),
    ("zoom_in", "Giãn timeline", "Timeline", ("Z", "=", "+", "Ctrl+=", "Ctrl++"), "page"),
    ("zoom_out", "Thu timeline", "Timeline", ("X", "-", "_", "Ctrl+-", "Ctrl+_"), "page"),
    ("snap_auto", "Bật/tắt tự động gắn", "Timeline", ("N",), "page"),
    ("snap_main", "Bật/tắt hút đoạn chính", "Timeline", ("P",), "page"),
    ("link", "Bật/tắt liên kết cả dòng sub", "Timeline", ("`", "~"), "page"),
    ("tl_new", "Dòng thời gian mới", "Dòng thời gian", ("Ctrl+Shift+N",), "page"),
    ("tl_next", "Sang dòng thời gian sau", "Dòng thời gian", ("Ctrl+Tab",), "page"),
    ("tl_prev", "Về dòng thời gian trước", "Dòng thời gian", ("Ctrl+Shift+Tab",), "page"),
    ("tl_close", "Đóng dòng thời gian (chưa ghim)", "Dòng thời gian", ("Ctrl+W",), "page"),
    ("export", "Xuất video", "Tệp", ("Ctrl+E",), "page"),
    ("save", "Lưu bản dựng", "Tệp", ("Ctrl+S",), "page"),
    ("open", "Mở bản dựng", "Tệp", ("Ctrl+O",), "page"),
    ("keys", "Bảng phím tắt", "Tệp", ("Ctrl+Alt+K",), "page"),
    ("find", "Tìm và thay trong phụ đề", "Tệp", ("Ctrl+F",), "page"),
)
IDS = tuple(a[0] for a in ACTIONS)
LABEL = {a[0]: a[1] for a in ACTIONS}
GROUP = {a[0]: a[2] for a in ACTIONS}
DEFAULTS = {a[0]: tuple(a[3]) for a in ACTIONS}
SCOPE = {a[0]: a[4] for a in ACTIONS}

MODS = ("Ctrl", "Shift", "Alt")
# ten phim Tk -> ten hien thi
NAMED = {"space": "Space", "delete": "Delete", "backspace": "BackSpace", "left": "Left", "right": "Right", "up": "Up", "down": "Down",
         "kp_left": "Left", "kp_right": "Right", "kp_up": "Up", "kp_down": "Down", "home": "Home", "end": "End", "kp_home": "Home", "kp_end": "End",
         "prior": "PageUp", "next": "PageDown", "tab": "Tab", "iso_left_tab": "Tab", "return": "Enter", "kp_enter": "Enter", "insert": "Insert",
         "kp_delete": "Delete", "escape": "Escape"}
SYMBOL = {"equal": "=", "plus": "+", "kp_add": "+", "minus": "-", "kp_subtract": "-", "underscore": "_", "grave": "`", "quoteleft": "`",
          "asciitilde": "~", "bracketleft": "[", "bracketright": "]", "comma": ",", "period": ".", "slash": "/", "backslash": "\\",
          "semicolon": ";", "apostrophe": "'"}
MOD_KEYS = {"shift_l", "shift_r", "control_l", "control_r", "alt_l", "alt_r", "meta_l", "meta_r", "super_l", "super_r", "caps_lock", "win_l", "win_r"}


def _vk_key(keycode):
    """Ma phim ao Windows (bo go tieng Viet doi keysym) -> ten phim."""
    if not isinstance(keycode, int) or isinstance(keycode, bool):
        return None
    if 0x41 <= keycode <= 0x5A or 0x30 <= keycode <= 0x39:
        return chr(keycode)
    return {0x20: "Space", 0x2E: "Delete", 0x08: "BackSpace", 0x25: "Left", 0x27: "Right", 0x24: "Home", 0x23: "End", 0x09: "Tab"}.get(keycode)


def key_name(keysym, char, keycode=None, windows=True):
    """Ten phim (khong kem phim bo tro). None = phim bo tro / khong nhan ra."""
    k = (keysym or "") if isinstance(keysym, str) else ""
    ch = (char or "") if isinstance(char, str) else ""
    low = k.lower()
    if low in MOD_KEYS:
        return None
    if low in NAMED:
        return NAMED[low]
    if low in SYMBOL:
        return SYMBOL[low]
    if len(low) == 1 and (low.isalnum() or low in "=+-_`~[],./\\;'"):
        return low.upper()
    if len(low) >= 2 and low[0] == "f" and low[1:].isdigit():
        return k.upper()
    if len(ch) == 1 and ch.isprintable() and not ch.isspace():
        return ch.upper()
    if windows:
        return _vk_key(keycode)
    return None


def combo_of(keysym, char, state, keycode=None, windows=True):
    """Su kien phim -> "Ctrl+Shift+Z" (thu tu Ctrl, Shift, Alt). Caps Lock khong tinh. Phim ky hieu (=, +, ~...) khong ghi Shift."""
    name = key_name(keysym, char, keycode, windows)
    if not name:
        return None
    try:
        state = int(state or 0)
    except (TypeError, ValueError):
        state = 0
    ctrl = bool(state & 0x4)
    alt = bool(state & (0x20000 if windows else 0x8))
    shift = bool(state & 0x1) and not (len(name) == 1 and not name.isalnum())
    parts = [m for m, on in (("Ctrl", ctrl), ("Shift", shift), ("Alt", alt)) if on]
    return "+".join(parts + [name])


def norm(combo):
    """Chuan hoa chu do nguoi dung go / tep luu: "shift+ctrl+z" -> "Ctrl+Shift+Z". Sai -> None."""
    if not isinstance(combo, str) or not combo.strip():
        return None
    raw = combo.strip()
    if raw in ("+", "-", "_", "=", "`", "~"):
        return raw
    bits = raw.split("+")
    if raw.endswith("++"):
        bits = raw[:-2].split("+") + ["+"]
    bits = [b.strip() for b in bits if b.strip()]
    if not bits:
        return None
    mods, key = set(), bits[-1]
    for b in bits[:-1]:
        lb = b.lower()
        if lb in ("ctrl", "control", "ctl"):
            mods.add("Ctrl")
        elif lb == "shift":
            mods.add("Shift")
        elif lb in ("alt", "option"):
            mods.add("Alt")
        else:
            return None
    lk = key.lower()
    alias = {"del": "Delete", "esc": "Escape", "pgup": "PageUp", "pageup": "PageUp", "pgdn": "PageDown", "pagedown": "PageDown",
             "enter": "Enter", "phím cách": "Space", "backspace": "BackSpace"}
    if len(key) == 1:
        name = key.upper() if key.isalnum() else key
    elif lk in alias:
        name = alias[lk]
    elif lk in NAMED:
        name = NAMED[lk]
    elif lk in SYMBOL:
        name = SYMBOL[lk]
    elif lk[:1] == "f" and lk[1:].isdigit():
        name = key.upper()
    else:
        return None
    if len(name) == 1 and not name.isalnum():
        mods.discard("Shift")
    return "+".join([m for m in MODS if m in mods] + [name])


class KeyMap:
    """Bang phim dang dung = mac dinh + phan nguoi dung doi (chi luu phan doi)."""

    def __init__(self, overrides=None):
        self.over = {}
        for a, combos in (overrides or {}).items():
            if a in DEFAULTS and isinstance(combos, (list, tuple)):
                self.over[a] = tuple(c for c in (norm(x) for x in combos) if c)
        self._build()

    def _build(self):
        self.by_action = {a: tuple(self.over.get(a, DEFAULTS[a])) for a in IDS}
        self.by_combo = {}
        for a in IDS:
            for c in self.by_action[a]:
                self.by_combo.setdefault(c, a)                     # trung phim: viec dung truoc trong danh sach thang

    @property
    def customized(self):
        return any(tuple(self.over[a]) != DEFAULTS[a] for a in self.over)

    def combos(self, action):
        return self.by_action.get(action, ())

    def lookup(self, combo):
        """Chu to hop -> ma viec. Chu cai co Shift ma khong gan rieng thi xem nhu khong Shift (S / Shift+S deu la Tach nhu truoc)."""
        if not combo:
            return None
        a = self.by_combo.get(combo)
        if a is None and "Shift+" in combo:
            bare = combo.replace("Shift+", "")
            name = bare.split("+")[-1]
            if len(name) == 1 and name.isalpha():
                a = self.by_combo.get(bare)
        return a

    def set(self, action, combos):
        """Gan to hop cho mot viec; to hop do dang thuoc viec khac thi go khoi viec kia. Tra ve cac viec bi go phim."""
        new = tuple(dict.fromkeys(c for c in (norm(x) for x in combos) if c))
        taken = []
        for other in IDS:
            if other == action:
                continue
            cur = self.by_action[other]
            keep = tuple(c for c in cur if c not in new)
            if keep != cur:
                self.over[other] = keep
                taken.append(other)
        self.over[action] = new
        self._clean()
        self._build()
        return taken

    def reset(self, action=None):
        if action is None:
            self.over = {}
        else:
            self.over.pop(action, None)
        self._build()

    def _clean(self):
        for a in list(self.over):
            if tuple(self.over[a]) == DEFAULTS[a]:
                del self.over[a]

    def conflicts(self):
        """To hop gan cho hon mot viec (sau khi nguoi dung doi): {to hop: [viec...]}."""
        seen = {}
        for a in IDS:
            for c in self.by_action[a]:
                seen.setdefault(c, []).append(a)
        return {c: v for c, v in seen.items() if len(v) > 1}

    def text(self, action, sep=" / "):
        """Chu hien thi tren nut / meo / menu: "S / Ctrl+B"; chua gan -> ""."""
        return sep.join(display(c) for c in self.combos(action))

    def to_json(self):
        return {a: list(c) for a, c in self.over.items()}


def display(combo):
    return {"Space": "Phím cách", "`": "~"}.get(combo, combo)


def prefs_file():
    import appinfo
    return Path(os.path.expanduser("~")) / appinfo.DATA_DIR / "edit_prefs.json"


def load(path=None):
    try:
        d = json.loads(Path(path or prefs_file()).read_text(encoding="utf-8"))
        return KeyMap(d.get("keys") if isinstance(d, dict) else None)
    except Exception:
        return KeyMap()


def save(km, path=None):
    f = Path(path or prefs_file())
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            if not isinstance(d, dict):
                d = {}
        except Exception:
            d = {}
        d["keys"] = km.to_json()
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, f)
        return True
    except OSError:
        return False


def help_text(km, jump=10):
    """Bang tom tat phim tat (o goc trang Edit), doc tu bang phim dang dung."""
    rows = []
    for a, label in (("zoom_in", "Giãn"), ("zoom_out", "Thu"), ("cut_head", "Cắt trái"), ("split", "Cắt đôi"), ("cut_tail", "Cắt phải"),
                     ("flip", "Lật ngang"), ("delete", "Xóa lớp đang chọn"), ("copy", "Sao chép clip"), ("paste", "Dán clip"),
                     ("copy_attrs", "Sao chép thuộc tính"), ("paste_attrs", "Dán thuộc tính"), ("undo", "Hoàn tác"), ("redo", "Làm lại"),
                     ("snap_auto", "Hút gắn"), ("snap_main", "Hút đoạn chính"), ("link", "Liên kết cả dòng sub"),
                     ("step_left", "Lùi %d khung" % jump), ("step_right", "Tới %d khung" % jump), ("to_start", "Về đầu bản dựng"),
                     ("tl_new", "Dòng thời gian mới"), ("export", "Xuất video")):
        t = km.text(a)
        if t:
            rows.append("%s   %s" % (t, label))
    rows.append("Kéo mép   Cắt / nới clip")
    rows.append("Ctrl+lăn   Giãn / thu · Lăn chuột   Cuộn các hàng")
    return "\n".join(rows)


# ---------------- hop thoai (Tk) ----------------
def open_dialog(page):
    """Bang «⌨ Phím tắt»: danh sach viec theo nhom, bam dup (hoac «Gán phím») roi bam to hop moi; «Mặc định» tung dong / tat ca."""
    import tkinter as tk
    from tkinter import ttk, messagebox
    import theme as T
    km = page.keys
    w = tk.Toplevel(page)
    w.title("Phím tắt")
    w.configure(bg=T.BG)
    try:
        w.transient(page.winfo_toplevel())
    except tk.TclError:
        pass
    tk.Label(w, text="Phím tắt trang Edit", font=T.FONTH, bg=T.BG, fg=T.TEXT, anchor="w").pack(fill="x", padx=14, pady=(12, 0))
    tk.Label(w, text="Bấm đúp một dòng (hoặc chọn rồi bấm «Gán phím»), sau đó bấm tổ hợp phím mới. Phím đang thuộc việc khác sẽ chuyển sang việc này.",
             font=T.FONTS, bg=T.BG, fg=T.MUTED, anchor="w", justify="left", wraplength=560).pack(fill="x", padx=14, pady=(2, 8))
    frame = tk.Frame(w, bg=T.BG)
    frame.pack(fill="both", expand=True, padx=14)
    tree = ttk.Treeview(frame, columns=("keys",), show="tree headings", height=18, selectmode="browse", style="Tool.Treeview")
    tree.heading("#0", text="Việc")
    tree.heading("keys", text="Phím")
    tree.column("#0", width=300)
    tree.column("keys", width=240)
    sb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=sb.set)
    tree.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")
    status = tk.StringVar(value="")

    def fill():
        sel = tree.selection()
        tree.delete(*tree.get_children())
        groups = {}
        for a in IDS:
            g = GROUP[a]
            if g not in groups:
                groups[g] = tree.insert("", "end", text=g, open=True)
            star = " •" if a in km.over else ""
            tree.insert(groups[g], "end", iid=a, text=LABEL[a] + star, values=(km.text(a) or "— chưa gán —",))
        if sel and tree.exists(sel[0]):
            tree.selection_set(sel[0])
            tree.see(sel[0])

    def changed():
        save(km)
        try:
            page.keys_changed()
        except Exception:
            pass
        fill()

    def capture(action=None):
        a = action or (tree.selection() or (None,))[0]
        if a not in DEFAULTS:
            status.set("Chọn một việc trong danh sách trước.")
            return
        cap = tk.Toplevel(w)
        cap.title("Gán phím")
        cap.configure(bg=T.BG)
        cap.transient(w)
        tk.Label(cap, text="«%s»" % LABEL[a], font=T.FONTB, bg=T.BG, fg=T.TEXT).pack(padx=20, pady=(14, 4))
        msg = tk.Label(cap, text="Bấm tổ hợp phím mới…  (Esc: hủy · Backspace một mình: gán Backspace)", font=T.FONTS, bg=T.BG, fg=T.MUTED)
        msg.pack(padx=20, pady=(0, 6))
        add = tk.BooleanVar(value=False)
        tk.Checkbutton(cap, text="Thêm vào phím đang có (không thay)", variable=add, bg=T.BG, fg=T.TEXT, selectcolor=T.INPUT,
                       activebackground=T.BG, activeforeground=T.TEXT).pack(padx=20, pady=(0, 12))

        def on_key(e):
            if (e.keysym or "") == "Escape" and not (int(e.state or 0) & 0x5):
                cap.destroy()
                return "break"
            c = combo_of(e.keysym, e.char, e.state, getattr(e, "keycode", None), os.name == "nt")
            if not c:
                return "break"
            combos = (list(km.combos(a)) + [c]) if add.get() else [c]
            taken = km.set(a, combos)
            cap.destroy()
            status.set("Đã gán %s cho «%s»%s." % (display(c), LABEL[a], (" (bỏ khỏi «%s»)" % "», «".join(LABEL[t] for t in taken)) if taken else ""))
            changed()
            return "break"
        cap.bind("<KeyPress>", on_key)
        cap.focus_force()
        try:
            cap.grab_set()
        except tk.TclError:
            pass

    def clear_one():
        a = (tree.selection() or (None,))[0]
        if a in DEFAULTS:
            km.set(a, [])
            status.set("Đã bỏ phím của «%s»." % LABEL[a])
            changed()

    def reset_one():
        a = (tree.selection() or (None,))[0]
        if a in DEFAULTS:
            km.reset(a)
            status.set("«%s» về phím mặc định." % LABEL[a])
            changed()

    def reset_all():
        if messagebox.askyesno("Phím tắt", "Đặt lại TẤT CẢ phím tắt về mặc định?", parent=w):
            km.reset()
            status.set("Đã đặt lại toàn bộ phím tắt mặc định.")
            changed()

    tree.bind("<Double-1>", lambda e: capture(tree.identify_row(e.y) or None))
    tree.bind("<Return>", lambda e: capture())
    bar = tk.Frame(w, bg=T.BG)
    bar.pack(fill="x", padx=14, pady=(8, 2))
    for text, fn, kind in (("Gán phím", capture, "primary"), ("Bỏ phím", clear_one, "soft"), ("Mặc định dòng này", reset_one, "soft"),
                           ("Đặt lại tất cả", reset_all, "soft")):
        T.Btn(bar, text, fn, kind=kind, padx=10, pady=5, font=T.FONTB).pack(side="left", padx=2)
    T.Btn(bar, "Đóng", w.destroy, kind="soft", padx=10, pady=5, font=T.FONTB).pack(side="right", padx=2)
    tk.Label(w, textvariable=status, font=T.FONTS, bg=T.BG, fg=T.ACCENT, anchor="w").pack(fill="x", padx=14, pady=(2, 12))
    fill()
    w.bind("<Escape>", lambda e: w.destroy())
    try:
        import edit_ask
        edit_ask.place_over_app(w, page)
    except Exception:
        pass
    return w
