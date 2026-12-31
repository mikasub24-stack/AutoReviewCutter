"""Bộ màu của từng video (mặt bàn, găng, tay áo, màu chữ) để các video không giống hệt nhau.

App đặt TIPS_LOOK khi dựng; 0 là bộ màu cũ. Mặt bàn luôn đậm và không phải gỗ để miếng gỗ, ống nổi rõ.
"""
import os

LOOKS = (
    # thảm xanh lá, găng vàng, chữ cam
    dict(bench=(40, 84, 70), mat=(44, 92, 74), fit=(46, 88, 76), line=(104, 150, 136),
         glove=(236, 172, 44), sleeve=(58, 76, 102), cuff=(70, 90, 118), accent=(255, 179, 36)),
    # thảm xanh dương, găng cam đỏ, chữ xanh da trời
    dict(bench=(46, 66, 102), mat=(50, 72, 110), fit=(52, 74, 112), line=(112, 140, 182),
         glove=(222, 98, 50), sleeve=(94, 98, 88), cuff=(110, 114, 102), accent=(96, 206, 255)),
    # thảm đỏ rượu, găng xanh dương, chữ vàng
    dict(bench=(96, 46, 52), mat=(104, 50, 56), fit=(108, 54, 60), line=(170, 110, 114),
         glove=(52, 128, 200), sleeve=(70, 72, 78), cuff=(86, 88, 96), accent=(255, 214, 64)),
    # thảm xám than, găng xanh lá, chữ xanh lá
    dict(bench=(82, 85, 94), mat=(88, 91, 100), fit=(90, 93, 102), line=(146, 150, 162),
         glove=(66, 160, 92), sleeve=(122, 72, 52), cuff=(140, 86, 64), accent=(146, 230, 122)),
    # thảm tím mận, găng da nâu vàng, chữ cam hồng
    dict(bench=(76, 54, 94), mat=(84, 60, 102), fit=(86, 62, 106), line=(146, 120, 168),
         glove=(206, 160, 104), sleeve=(38, 82, 86), cuff=(50, 98, 102), accent=(255, 150, 112)),
)

try:
    LOOK = LOOKS[int(os.environ.get("TIPS_LOOK") or 0) % len(LOOKS)]
except ValueError:
    LOOK = LOOKS[0]
