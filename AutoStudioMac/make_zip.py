# -*- coding: utf-8 -*-
r"""Nen thu muc ban build thanh zip de cap nhat:  python make_zip.py dist\AutoStudio dist\AutoStudio_v2.0.0.zip
 - Bang thu vien zipfile cua Python (khong dung Compress-Archive cua PowerShell: no loi voi tep > 2 GB va ghi dau '\\' trong ten tep).
 - Dat toan bo tep trong MOT thu muc goc ten theo thu muc nguon; ten tep dung dau '/'; zip64 neu can. In tien do moi ~10%."""
import os, sys, zipfile


def main(src, out):
    src = os.path.abspath(src)
    if not os.path.isdir(src):
        print("Khong thay thu muc: %s" % src)
        return 1
    top = os.path.basename(src.rstrip("\\/"))
    files = []
    for r, _, fs in os.walk(src):
        for f in fs:
            files.append(os.path.join(r, f))
    files.sort()
    total = sum(os.path.getsize(f) for f in files) or 1
    tmp = out + ".tmp"
    done, last = 0, -1
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as z:
        for f in files:
            z.write(f, top + "/" + os.path.relpath(f, src).replace(os.sep, "/"))
            done += os.path.getsize(f)
            pct = int(done * 10 / total)
            if pct != last:
                last = pct
                print("  nen zip %d%%" % (pct * 10), flush=True)
    os.replace(tmp, out)
    print("Da tao %s (%.0f MB)" % (out, os.path.getsize(out) / 1048576.0))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]) if len(sys.argv) > 2 else 1)
