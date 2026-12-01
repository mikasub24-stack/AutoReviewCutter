# -*- coding: utf-8 -*-
"""Danh sach tai (tab «Tai video») dang CHU: moi video mot dong - o chon, so tap, ten, %, trang thai; tai xong co ✔ va van nam trong danh sach.
Chi co phan dinh dang chu / chon dong (khong dung tkinter) de kiem duoc khong can man hinh; phan ve len Treeview nam trong tab.py."""
import time

from . import core

CHECK_ON, CHECK_OFF = "☑", "☐"
TAGS = ("ok", "err", "run", "pause", "wait")


def title_of(it):
    return it.get("title") or it.get("url") or ""


def pct_cell(it):
    """Cot «%»: dang tai / tam dung -> «42%»; da xong -> «✔ 100%»; cho / hang doi / loi -> trong."""
    st = it["status"]
    if st == "Hoàn tất":
        return "✔ 100%"
    pct = float(it.get("pct") or 0)
    if st in ("Đang tải", "Đang xử lý...", "Thử lại", "Tạm dừng", "Đang dừng..."):
        return "%d%%" % int(pct) if pct > 0 or st == "Đang tải" else ""
    return ""


def status_cell(it, now=None):
    """Cot «Trang thai» -> (chu, the mau). The mau: ok / err / run / pause / wait."""
    st = it["status"]
    if st == "Hoàn tất":
        return "✔ Đã lưu xong", "ok"
    if st == "Lỗi":
        return "✘ Lỗi: " + (it.get("msg") or "").strip()[:90].replace("\n", " "), "err"
    if st == "Thử lại":
        return "↻ Lỗi, tự thử lại lần %s/%s" % (it.get("tries", 1), core.MAX_TRIES), "pause"
    if st == "Đang tải":
        now = time.time() if now is None else now
        if it.get("aria") and now - float(it.get("last_prog") or 0) > 3:
            idle_a = now - float(it.get("last_prog") or 0)
            if idle_a > 10:
                return "⏳ aria2c chờ dữ liệu %d giây… (tự nối lại nếu đứt)" % int(idle_a), "run"
            return "⏳ ⚡ aria2c đang tải đa kết nối…", "run"       # aria2c luc dau chua bao % -> thong bao thay the
        lp = float(it.get("last_prog") or 0)
        idle = now - lp if lp else 0
        if it.get("retry") and now - float(it.get("retry_at") or 0) < 90 and idle > 2:
            return "↻ Mạng đứt, đang nối lại (lần %s)…" % it["retry"], "run"       # yt-dlp dang tu thu lai: khong de % dung yen ma khong giai thich
        if idle > 10:
            return "⏳ Chờ dữ liệu %d giây… (tự nối lại nếu đứt)" % int(idle), "run"   # truoc day hien mai toc do cu → tuong da treo
        return "⏳ ⚡ %s · còn %s" % (core.fmt_speed(it.get("bps")), it.get("eta") or "--:--"), "run"
    if st == "Đang xử lý...":
        return "⏳ Đang ghép video + âm thanh…", "run"
    if st in ("Tạm dừng", "Đang dừng..."):
        return "❚❚ Tạm dừng", "pause"
    if st == "Hàng đợi":
        return "… Đang chờ đến lượt", "wait"
    if it.get("fetching"):
        return "… Đang lấy tên", "wait"
    return "… Chờ", "wait"


def row_values(it, checked=False, now=None):
    """(o chon, #, ten, %, trang thai) va the mau cua mot dong."""
    txt, tag = status_cell(it, now)
    return (CHECK_ON if checked else CHECK_OFF, it.get("idx", ""), title_of(it), pct_cell(it), txt), tag


def counts(items):
    """(xong, loi, tam dung, dang tai / cho) - dung cho dong tong ket phia tren danh sach."""
    its = list(items)
    ok = sum(1 for i in its if i["status"] == "Hoàn tất")
    er = sum(1 for i in its if i["status"] == "Lỗi")
    pa = sum(1 for i in its if i["status"] in ("Tạm dừng", "Đang dừng..."))
    return ok, er, pa, len(its) - ok - er - pa


def insert_index(order, iid, present):
    """Vi tri chen mot dong vao danh sach dang hien (present = tap iid dang co trong bang) sao cho dung thu tu `order`. None = chen cuoi."""
    if not order or order[-1] == iid:
        return None
    n = 0
    for i in order:
        if i == iid:
            return n
        if i in present:
            n += 1
    return None


def targets(clicked, selected):
    """Chuot phai: dong bam nam trong cac dong dang chon -> tac dong len ca nhom; khong thi chi dong do."""
    sel = list(selected)
    return sel if clicked in sel else [clicked]
