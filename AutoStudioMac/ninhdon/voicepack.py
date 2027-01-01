# -*- coding: utf-8 -*-
"""Gói giọng dựng sẵn: mã giọng tính trước, cất trong một tệp mã hoá đi kèm bộ cài riêng. Không có tệp này thì app không có các giọng đó.

Kho mã nguồn và bản phát hành công khai chỉ có phần đọc; tệp giọng không bao giờ nằm ở đó. Mã hoá chỉ để tệp không mở ra đọc thẳng
được: khoá nằm trong chương trình, ai có cả chương trình lẫn tệp thì giải được."""
import os

PACK_FILE = "voices.vpk"
SETUP_TAIL = b"ASVPACK1"          # bo cai: [goi][do dai 10 chu so][SETUP_TAIL] noi vao cuoi tep Setup (installer.iss tach ra)

# Ma doc goi: dung chung cho app va cho tien trinh giong (engine.py chen doan nay vao worker.py).
SRC = r'''
PACK_MAGIC = b"ASVPK1\0\0"


def pack_key(nonce):
    import hashlib
    return hashlib.sha256(b"AutoStudio voice pack v1" + nonce).digest()


def pack_xor(key, data):
    import hashlib
    ks = b"".join(hashlib.sha256(key + i.to_bytes(8, "little")).digest() for i in range((len(data) + 31) // 32))
    return bytes(a ^ b for a, b in zip(data, ks))


def pack_open(raw):
    """Noi dung tep goi -> dict. Tep hong hoac bi sua -> ValueError."""
    import hashlib, hmac, json, zlib
    nonce, body, tag = raw[8:24], raw[24:-32], raw[-32:]
    key = pack_key(nonce)
    if len(raw) < 56 or raw[:8] != PACK_MAGIC or not hmac.compare_digest(hmac.new(key, nonce + body, hashlib.sha256).digest(), tag):
        raise ValueError("Tệp giọng đi kèm bị hỏng. Hãy chạy lại bộ cài.")
    return json.loads(zlib.decompress(pack_xor(key, body)).decode("utf-8"))
'''
exec(SRC)


def seal(data):
    """dict -> noi dung tep goi."""
    import hashlib, hmac, json, zlib
    nonce = os.urandom(16)
    key = pack_key(nonce)
    body = pack_xor(key, zlib.compress(json.dumps(data, ensure_ascii=False).encode("utf-8"), 9))
    return PACK_MAGIC + nonce + body + hmac.new(key, nonce + body, hashlib.sha256).digest()


def add_to_setup(setup, pack, out):
    """Tao bo cai rieng: chep tep Setup roi noi goi giong vao cuoi."""
    import shutil
    with open(pack, "rb") as fh:
        blob = fh.read()
    pack_open(blob)
    shutil.copyfile(setup, out)
    with open(out, "ab") as fh:
        fh.write(blob + b"%010d" % len(blob) + SETUP_TAIL)
