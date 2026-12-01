# -*- coding: utf-8 -*-
"""Sinh update.json cho ban cap nhat tu dong. build.bat goi:  python make_update.py dist/AutoStudio_Setup_2.0.0.exe   (hoac ...zip neu khong co Inno Setup)
Ket qua: tep update.json canh tep cai dat (version, url TUONG DOI = ten tep, sha256, size, ghi chu = muc moi nhat cua appinfo.CHANGELOG).
Ban dat CA HAI tep len cung 1 cho tren mang (vd 2 tep dinh kem cua 1 Release tren GitHub), roi ghi dia chi cua update.json vao appinfo.UPDATE_URL.
Neu tep nam o DIA CHI KHAC update.json (vd moi tep 1 link rieng): python make_update.py <tep> https://may-chu/thu-muc/   (hoac  set UPDATE_BASE=https://may-chu/thu-muc/  truoc khi build)
hoac sua truong "url" trong update.json thanh link day du cua tep (tep JSON thuong)."""
import os, sys, json, time, hashlib
import appinfo


def main(zip_path, base=""):
    if not os.path.isfile(zip_path):
        print("Khong thay tep cai dat / zip: %s" % zip_path)
        return 1
    h = hashlib.sha256()
    with open(zip_path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    notes = []
    for ver, items in appinfo.CHANGELOG:
        if ver == appinfo.VERSION:
            notes = list(items)
            break
    name = os.path.basename(zip_path)
    base = (base or os.environ.get("UPDATE_BASE", "")).strip()
    url = (base if base.lower().endswith((".zip", ".exe")) else base.rstrip("/") + "/" + name) if base else name
    d = dict(version=appinfo.VERSION, url=url, sha256=h.hexdigest(), size=os.path.getsize(zip_path),
             date=time.strftime("%Y-%m-%d"), notes=notes)
    out = os.path.join(os.path.dirname(os.path.abspath(zip_path)), "update.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    print("Da tao %s  (ban %s, %.0f MB, sha256 %s...)" % (out, d["version"], d["size"] / 1048576.0, d["sha256"][:12]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "") if len(sys.argv) > 1 else 1)
