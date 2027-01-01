# -*- coding: utf-8 -*-
"""CI: dựng bộ cài thử có gói giọng GIẢ (không có gì của giọng thật) để kiểm bước tách gói trong installer.iss.
Dùng: python voicepack_smoke.py <bộ cài> <gói giả ghi ra> <bộ cài có gói>"""
import sys

from ninhdon import clonevoice as CV, voicepack as VP

setup, pack, out = sys.argv[1:4]
fake = {"style": "goc", "emb": [0.0], "codes": [[0]]}
with open(pack, "wb") as fh:
    fh.write(VP.seal({"sr": 48000, "voices": {CV.HN_NAME: fake, CV.TM_NAME: dict(fake, style="tm")}}))
VP.add_to_setup(setup, pack, out)
