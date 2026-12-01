# -*- coding: utf-8 -*-
"""Cho phep chuong trinh chu (Auto Studio) NHUNG cac trang SubVoice vao cung cua so: dung chung bang mau, nut bo goc, cong tac cua chu, doi ten thuong hieu.
Chay doc lap (python SubVoice.py) thi THEME = None va moi thu giu nguyen nhu cu. Chu goi use() TRUOC KHI nap bat ky trang nao."""
THEME = None            # module giao dien cua chu (co BG, PANEL, INPUT, BORDER, TEXT, MUTED, ACCENT, Btn, Switch...)
NAME = "SubVoice"       # ten hien trong hop thoai / thong bao
VERSION = None          # phien ban cua chuong trinh chu (hien o trang du lieu)


def use(theme_module, name=None, version=None):
    global THEME, NAME, VERSION
    THEME = theme_module
    if name:
        NAME = name
    if version:
        VERSION = version
