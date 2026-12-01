# -*- coding: utf-8 -*-
"""Quan ly cache: moi tool dang ky cac muc cache cua minh (providers); trang chu hien thanh 1 bang de xoa chon loc.
Loai muc (kind): safe = cache an toan (tu tao lai) | log = log go loi | login = ho so dang nhap (phai dang nhap lai) |
                 model = model AI (tai lai duoc) | work = du lieu lam viec (xoa thi mat ban dich / du an)."""
import os, shutil

from . import store

KINDS = {"safe": ("🧹", "cache (an toàn)"), "log": ("📄", "log gỡ lỗi"), "login": ("🔐", "hồ sơ đăng nhập"), "model": ("🧠", "model AI (tải lại được)"),
         "work": ("📁", "dữ liệu làm việc")}
PROVIDERS = []


def register(fn):
    """fn() -> list[dict(group, name, paths, kind, note, locked)] ; goi lai moi lan quet de duong dan luon moi."""
    if fn not in PROVIDERS:
        PROVIDERS.append(fn)
    return fn


def items():
    out = []
    for p in PROVIDERS:
        try:
            out += p()
        except Exception as e:
            store.log("cachemgr provider loi: %s" % e)
    return out


def measure(paths):
    """-> (so byte, so file)"""
    size = cnt = 0
    for p in paths:
        if os.path.isfile(p):
            try:
                size += os.path.getsize(p)
                cnt += 1
            except OSError:
                pass
        elif os.path.isdir(p):
            for r, _, fs in os.walk(p):
                for f in fs:
                    try:
                        size += os.path.getsize(os.path.join(r, f))
                        cnt += 1
                    except OSError:
                        pass
    return size, cnt


def delete(paths):
    """Xoa noi dung cac duong dan (thu muc giu lai, rong). Tra ve (so file da xoa, loi[])."""
    n, errs = 0, []
    for p in paths:
        try:
            if os.path.isfile(p):
                os.remove(p)
                n += 1
            elif os.path.isdir(p):
                for name in os.listdir(p):
                    q = os.path.join(p, name)
                    try:
                        if os.path.isdir(q) and not os.path.islink(q):
                            n += sum(len(fs) for _, _, fs in os.walk(q))
                            shutil.rmtree(q)
                        else:
                            os.remove(q)
                            n += 1
                    except Exception as e:
                        errs.append("%s: %s" % (name, e))
        except Exception as e:
            errs.append("%s: %s" % (p, e))
    return n, errs


# ---------------------------------------------------------------- cac muc cua SubVoice
def _browser_running():
    from . import browser
    return browser.port_open()


@register
def subvoice_items():
    def locked_login():
        return "Trình duyệt AI của SubVoice đang chạy — hãy đóng nó (nút 'Đóng trình duyệt' ở mục Bộ nhớ) rồi xoá." if _browser_running() else ""
    return [
        {"group": "Dịch phụ đề", "name": "Ảnh chụp lỗi trình duyệt (debug)", "paths": [store.DEBUG], "kind": "safe"},
        {"group": "Dịch phụ đề", "name": "Bộ nhớ bản dịch (bản dịch đã có + dòng bạn sửa tay)", "paths": [store.CACHE], "kind": "work",
         "note": "Xoá thì lần sau dịch lại từ đầu và mất chữ bạn đã sửa tay trong bảng (tệp SRT đã lưu thì không sao)."},
        {"group": "Trình duyệt tự động", "name": "Hồ sơ trình duyệt AI web (phải đăng nhập lại)", "paths": [store.PROFILE], "kind": "login", "locked": locked_login},
        {"group": "Hệ thống & log", "name": "Tệp log gỡ lỗi (log.txt)", "paths": [store.LOG], "kind": "log"},
    ]


def relocate(new_dir, move=True):
    """Doi thu muc luu du lieu/cache sang noi khac (vd o D: cho do day o C:). Co hieu luc tu lan chay sau. Tra ve danh sach loi."""
    new_dir = os.path.abspath(new_dir)
    errs = []
    if os.path.abspath(store.DATA) == new_dir:
        return errs
    os.makedirs(new_dir, exist_ok=True)
    if move and os.path.isdir(store.DATA):
        for name in os.listdir(store.DATA):
            src, dst = os.path.join(store.DATA, name), os.path.join(new_dir, name)
            try:
                if os.path.exists(dst):
                    if os.path.isdir(src):
                        shutil.copytree(src, dst, dirs_exist_ok=True)
                        shutil.rmtree(src, ignore_errors=True)
                    else:
                        os.replace(src, dst)
                else:
                    shutil.move(src, dst)
            except Exception as e:
                errs.append("%s: %s" % (name, e))
    store.set_data_dir(new_dir)
    return errs
