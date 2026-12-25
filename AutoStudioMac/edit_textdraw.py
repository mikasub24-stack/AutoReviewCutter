"""Vẽ một lớp chữ cho khung xem theo ĐÚNG cách libass vẽ lúc xuất MP4: cỡ chữ là chiều cao dòng, chân chữ đặt như libass,
nên chữ nhìn thấy trong khung xem bằng chữ trong video. Gồm đậm / nghiêng / gạch chân, giãn chữ, giãn dòng, chữ cong,
tô viền, phông nền, rực sáng, bóng, tô sáng từng từ và kiểu chạy từng chữ."""
import math

from PIL import Image, ImageDraw, ImageFilter

import edit_render as core

SHEAR = .27          # do nghieng cua chu "nghieng gia" (gan voi libass)


def _rgb(c, fallback=(255, 255, 255)):
    s = str(c or "")
    if s.startswith("#") and len(s) == 7:
        try:
            return tuple(int(s[k:k + 2], 16) for k in (1, 3, 5))
        except ValueError:
            pass
    return fallback


def render(layer, caption, frame_w, frame_h, t):
    """layer: lop chu; caption: chu da ngat dong (core.wrapped_text); frame_w/h: khung xem (px); t: giay tren timeline.
    Tra ve anh RGBA (chua tinh do mo / xoay) hoac None neu khong nap duoc phong chu."""
    fg, outline, bg, shadow = core.palette_of(layer)
    X = core.txs(layer)
    S = core.text_style(layer)
    k = frame_h / 1080.0
    fs = max(9, round(frame_h * layer["size"]))
    token = str(layer.get("font_file") or "")
    family = str(layer.get("font") or "Arial")
    ratio, base = core.font_em(token, family)
    face = core._wrap_face(token, family, max(6, round(fs * ratio)))
    em = face.size
    ls = S["ls"] * k
    pitch = fs + S["lh"] * k
    bw = max(1, round(em / 40.0)) if S["b"] else 0
    sw = 2 if outline else 0
    if "outline_1080" in layer:
        outline, px = core.caption_outline(layer, frame_h)
        sw = max(1, round(px)) if px else 0
    custom = core.custom_bg(layer) and not S["curve"]
    gl = int(round(float(X.get("glw", 8) or 8) * k * 2.4)) if X.get("glow") else 0
    sd = 0
    if shadow and not any(core.char_anims(layer)):
        sd = float(X.get("shd", 5) or 0) * k if "shadow" in X else 2 * k * 1.6
        sd = max(1, round(sd))

    adv = lambda s: face.getlength(s) + ls * len(s)
    pieces = []                                    # (chu, x trong khoi, y chan chu, goc xoay, mau, do ro 0..1)
    rules = []                                     # gach chan: (x0, x1, y)
    if S["curve"]:
        chars = list(caption.replace("\n", " "))
        advs = [adv(c) for c in chars]
        for c, a, (dx, dy, rot) in zip(chars, advs, core.curve_layout(advs, S["curve"])):
            if not c.isspace():
                pieces.append((c, dx - a / 2.0, dy, rot, fg, 1.0))
        if not pieces:
            return None
        lefts = [p[1] for p in pieces]
        rights = [p[1] + face.getlength(p[0]) for p in pieces]
        ys = [p[2] for p in pieces]
        x_lo, x_hi = min(lefts), max(rights)
        y_lo, y_hi = min(ys) - fs / 2.0, max(ys) + fs / 2.0
        textw, texth = x_hi - x_lo, y_hi - y_lo
    else:
        lines = caption.split("\n")
        widths = [adv(line) for line in lines]
        widest = max(widths + [1.0])
        textw, texth = widest, pitch * (len(lines) - 1) + fs
        x_lo, y_lo = 0.0, 0.0

    extra = sw + bw + (fs * SHEAR / 2 if S["i"] else 0)
    if custom:
        tw, th = core.caption_box(layer, caption, fs, frame_w)
    else:
        tw, th = textw + 2 * extra + 14, texth + 2 * sw + 6
    tw, th = int(round(tw)), int(round(th))
    tail = core.bubble_tail(tw, th) if bg and X.get("bub") == "speech" and not S["curve"] else None
    need_w = max(tw, int(math.ceil(textw + 2 * extra)) + 4)
    need_h = max(th, int(math.ceil(texth + 2 * sw)) + 4)
    pad = max(gl, int(th * .5) if tail else 0, sd + 2, int(fs * .25))
    W, H = need_w + 2 * pad, need_h + 2 * pad
    ox, oy = (W - textw) / 2.0 - x_lo, (H - texth) / 2.0 - y_lo

    if not S["curve"]:
        ks = core.kara_times(layer)
        anim = core.char_anims(layer)
        karaoke = ks and sum(len(x.split()) for x in lines) == len(ks)
        said = core.kara_spoken(layer, t) if karaoke else 0
        hl = core.kara_colour(layer) if karaoke else fg
        units, ui, n, wi = [], 0, 0, 0
        if not karaoke and any(anim):
            units = core.char_units(caption, any(a in core._WORD_ANIMS for a in (anim[0], anim[2]) if a))
            n = sum(1 for _, sp in units if not sp)
        for li, line in enumerate(lines):
            x = (widest - widths[li]) / 2.0
            y = li * pitch + base * fs
            if S["u"] and line.strip():
                rules.append((x, x + widths[li] - ls, y + em * .12))
            if karaoke:
                at = 0
                for word in line.split():
                    at = line.index(word, at)
                    pieces.append((word, x + adv(line[:at]), y, 0, hl if wi < said else fg, 1.0))
                    wi += 1
                    at += len(word)
            elif not units:
                if ls:
                    pieces.extend((c, x + face.getlength(line[:i]) + ls * i, y, 0, fg, 1.0) for i, c in enumerate(line) if not c.isspace())
                else:
                    pieces.append((line, x, y, 0, fg, 1.0))
        if units:
            rel = t - float(layer.get("start", 0))
            li, x = 0, (widest - widths[0]) / 2.0
            for txt, sp in units:
                if sp:
                    if "\n" in txt:
                        li = min(li + txt.count("\n"), len(lines) - 1)
                        x = (widest - widths[li]) / 2.0
                    else:
                        x += adv(txt)
                    continue
                al, sc, col = core.char_state(layer, rel, ui, n, *anim)
                ui += 1
                al = max(0.0, min(1.0, al * min(1.0, sc)))
                if al > .01:
                    pieces.append((txt, x, li * pitch + base * fs, 0, col or fg, al))
                x += adv(txt)

    tile = Image.new("RGBA", (W, H))
    g = ImageDraw.Draw(tile)
    if bg and not S["curve"]:
        bx, by = (W - tw) // 2, (H - th) // 2
        radius = core.box_radius(tw, th, core.bg_round(layer)) if custom else 3
        g.rounded_rectangle((bx, by, bx + tw - 1, by + th - 1), radius=radius, fill=bg)
        if tail:
            g.polygon([(bx + a, by + b) for a, b in tail], fill=bg)

    def paint(mode):
        """Mot lop rieng: 'glow' | 'shadow' | 'face'."""
        layer_img = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(layer_img)
        for txt, x, y, rot, col, al in pieces:
            A = int(255 * al)
            if mode == "glow":
                fill, edge, width = (0, 0, 0, 0), _rgb(X.get("glow")) + (A,), max(1, gl // 2)
            elif mode == "shadow":
                fill = _rgb(X.get("shc"), (8, 9, 16)) + (A,)
                edge, width = fill, sw + bw
            else:
                fill = _rgb(col) + (A,)
                edge, width = fill, bw
            dx = dy = 0
            if mode == "shadow":
                dx = dy = sd
            strokes = []
            if mode == "face" and sw and outline:
                line_c = _rgb(outline) + (A,)
                strokes.append((line_c, line_c, sw + bw))
            strokes.append((fill, edge, width))
            if rot == 0 and not S["curve"]:
                for f, e, w in strokes:
                    d.text((ox + x + dx, oy + y + dy), txt, font=face, fill=f, anchor="ls", stroke_width=w, stroke_fill=e)
                continue
            # chu cong: ve tung chu ra o nho roi xoay quanh tam dong
            m = sw + bw + max(2, gl // 2)
            a = face.getlength(txt)
            cell = Image.new("RGBA", (int(a + 2 * m) + 2, int(fs + 2 * m) + 2))
            cd = ImageDraw.Draw(cell)
            for f, e, w in strokes:
                cd.text((m, m + base * fs), txt, font=face, fill=f, anchor="ls", stroke_width=w, stroke_fill=e)
            if S["u"]:
                cd.rectangle((m, m + base * fs + em * .1, m + a + ls, m + base * fs + em * .1 + max(1, em * .06)), fill=strokes[-1][0])
            if rot:
                cell = cell.rotate(rot, resample=Image.BICUBIC, expand=True)
            cx, cy = ox + x + a / 2.0 + dx, oy + y + dy
            layer_img.alpha_composite(cell, (max(0, int(round(cx - cell.width / 2.0))), max(0, int(round(cy - cell.height / 2.0)))))
        if rules and mode != "glow":
            col = _rgb(X.get("shc"), (8, 9, 16)) if mode == "shadow" else _rgb(fg)
            off = sd if mode == "shadow" else 0
            thick = max(1, round(em * .065))
            for x0, x1, y in rules:
                if mode == "face" and sw and outline:
                    d.rectangle((ox + x0 - sw, oy + y - sw, ox + x1 + sw, oy + y + thick - 1 + sw), fill=_rgb(outline) + (255,))
                d.rectangle((ox + x0 + off, oy + y + off, ox + x1 + off, oy + y + off + thick - 1), fill=col + (255,))
        if S["i"]:                                                    # nghieng: xo ngang quanh chan chu cua TUNG dong
            if S["curve"]:
                layer_img = _shear(layer_img, H / 2.0)
            else:
                whole = Image.new("RGBA", (W, H))
                rows = max(1, len(caption.split("\n")))
                for li in range(rows):
                    top = 0 if li == 0 else int(oy + li * pitch)
                    bottom = H if li == rows - 1 else int(oy + (li + 1) * pitch)
                    band = Image.new("RGBA", (W, H))
                    band.paste(layer_img.crop((0, top, W, bottom)), (0, top))
                    whole.alpha_composite(_shear(band, oy + li * pitch + base * fs))
                layer_img = whole
        return layer_img

    if gl:
        tile.alpha_composite(paint("glow").filter(ImageFilter.GaussianBlur(max(1, gl / 2.4))))
    if sd:
        tile.alpha_composite(paint("shadow"))
    tile.alpha_composite(paint("face"))
    return tile


def _shear(img, baseline):
    return img.transform(img.size, Image.AFFINE, (1, SHEAR, -SHEAR * baseline, 0, 1, 0), resample=Image.BICUBIC)
