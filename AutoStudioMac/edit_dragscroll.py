"""Giu chuot keo de cuon (nhu CapCut / dien thoai) cho cac vung cuon doc cua trang Edit.

Goi area(canvas) la xong: ca canvas va moi o ben trong (ke ca o tao sau nay) giu chuot keo len / xuong la cuon.
Bam (khong keo) van nhu cu: lan bam duoc giu lai roi phat lai cho o do luc tha chuot, nen keo ngang qua mot o mau
khong lam ap mau do. O tu dung thao tac keo (thanh keo, o go chu, hop chon) thi de yen."""
import tkinter as tk

TAG = "DragScroll"
SLACK = 6                 # nhich duoi ngan nay px thi van la bam
_held = {}


def area(canvas):
    """Danh dau canvas cuon doc (yscrollcommand) la vung keo duoc."""
    canvas._drag_area = True
    try:
        root = canvas._root()
        if not getattr(root, "_drag_hooked", False):
            root.bind_class(TAG, "<ButtonPress-1>", _press)
            root.bind_class(TAG, "<Double-Button-1>", lambda e: None if e.widget.bind("<Double-Button-1>") else _press(e))
            root.bind_class(TAG, "<B1-Motion>", _motion)
            root.bind_class(TAG, "<ButtonRelease-1>", _release)
            root.bind_all("<Enter>", _arm, add="+")          # gan the khi chuot di vao: luoi o ve lai luc nao cung dung
            root._drag_hooked = True
        _tag(canvas)
    except (AttributeError, tk.TclError):
        pass              # ban Tk gia trong bai thu khong co bind_class


def _areas(w):
    """Cac vung cuon bao quanh w, tu trong ra ngoai (khong vuot qua cua so con: bang chon font, hop thoai)."""
    while w is not None:
        if getattr(w, "_drag_area", False):
            yield w
        if isinstance(w, (tk.Tk, tk.Toplevel)):
            return
        w = getattr(w, "master", None)


def _tag(w):
    tags = w.bindtags()
    if TAG not in tags:
        w.bindtags((TAG,) + tags)


def _arm(e):
    w = e.widget
    try:
        if not isinstance(w, (tk.Frame, tk.Label, tk.Canvas)) or w.bind("<B1-Motion>"):
            return
        if next(_areas(w), None) is not None:
            _tag(w)
    except (AttributeError, tk.TclError):
        pass


def _height(cv):
    """Chieu cao noi dung cuon (px); 0 neu khong co."""
    box = str(cv.cget("scrollregion")).split()
    if len(box) == 4:
        return float(box[3]) - float(box[1])
    return 0.


def _press(e):
    _held.clear()
    try:
        cv = next((c for c in _areas(e.widget) if _height(c) > c.winfo_height() + 1), None)
        if cv is None:            # chang co gi de cuon: bam nhu binh thuong
            return None
        _held.update(w=e.widget, cv=cv, x=e.x, y=e.y, X=e.x_root, Y=e.y_root, top=cv.canvasy(0), moved=False)
    except (AttributeError, tk.TclError):
        return None
    return "break"


def _motion(e):
    if _held.get("w") is not e.widget:
        return None
    dy = e.y_root - _held["Y"]
    if abs(e.x_root - _held["X"]) >= SLACK * 4:      # truot ngang han ra ngoai: khong tinh la bam
        _held["off"] = True
    if _held["moved"] or abs(dy) >= SLACK:
        _held["moved"] = True
        cv = _held["cv"]
        total = _height(cv)
        if total > 0:
            cv.yview_moveto(max(0., _held["top"] - dy) / total)
    return "break"


def _release(e):
    if _held.get("w") is not e.widget:
        return None
    st = dict(_held)
    _held.clear()
    w = st["w"]
    if not st["moved"] and not st.get("off") and w.winfo_exists():          # chi la bam: phat lai lan bam cho o
        tags = w.bindtags()
        w.bindtags(tuple(t for t in tags if t != TAG))
        try:
            w.event_generate("<ButtonPress-1>", x=st["x"], y=st["y"], rootx=st["X"], rooty=st["Y"])
            if w.winfo_exists():
                w.event_generate("<ButtonRelease-1>", x=e.x, y=e.y, rootx=e.x_root, rooty=e.y_root)
        finally:
            if w.winfo_exists():
                w.bindtags(tags)
    return "break"
