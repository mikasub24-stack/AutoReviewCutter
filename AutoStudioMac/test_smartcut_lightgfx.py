"""SmartCut: man hinh quang cao / mockup app / infographic NEN TRANG khong duoc lam canh phim (frame_flags + make_window_filter).
Dung dung cac so da luu trong cache phan tich (mean, flat, sat...) nen video da phan tich roi khong phai quet lai."""
import unittest

import numpy as np

from smartcut import core

H, W = core.AH, core.AW
FPS = core.FPS


def features(frames):
    """Cac so cache cho moi khung, cung cong thuc voi core.analyze (chi giu nhung gi frame_flags / cua so can)."""
    rgb = np.asarray(frames, np.uint8)
    g = ((rgb[..., 0].astype(np.uint16) * 77 + rgb[..., 1].astype(np.uint16) * 150 + rgb[..., 2].astype(np.uint16) * 29) >> 8).astype(np.uint8)
    gf = g.astype(np.float32)
    n = len(g)
    grad = np.maximum(np.abs(np.diff(gf, axis=2))[:, :-1, :], np.abs(np.diff(gf, axis=1))[:, :, :-1])
    dk = gf < 26
    mx = rgb.max(axis=3).astype(np.int16) - rgb.min(axis=3)
    pal = []
    for i in range(n):
        cnt = np.sort(np.bincount(g[i].ravel(), minlength=256))[::-1]
        pal.append(int(np.searchsorted(np.cumsum(cnt) / cnt.sum(), 0.90) + 1))
    return dict(
        mean=gf.reshape(n, -1).mean(axis=1), std=gf.reshape(n, -1).std(axis=1), sharp=np.full(n, 300.),
        diff=np.full(n, 4.), hist=np.full(n, .02), mfrac=np.full(n, .05), scene_motion=np.full(n, .06),
        dark=dk.reshape(n, -1).mean(axis=1), dflat=(dk[:, :-1, :-1] & (grad <= 2)).reshape(n, -1).mean(axis=1),
        flat=(grad <= 2).reshape(n, -1).mean(axis=1), edge=(grad > 40).reshape(n, -1).mean(axis=1),
        pal=np.array(pal, np.float32), sat=mx.reshape(n, -1).mean(axis=1) / 255.0, screen=np.zeros(n, bool))


def promo(variant=0):
    """Nen trang, mockup dien thoai tim, the tien te, dong chu to: giong man quang cao app doi tien."""
    # nen trang hoi chuyen sac do (236..252) nhu anh that: co ~16 muc xam nen luat cu 'it mau + phang' (pal <= 6) khong bat duoc
    f = np.empty((H, W, 3), np.uint8)
    f[:] = (236 + np.arange(H) * 16 // H)[:, None, None]
    x0 = 70 + 2 * variant
    f[8:56, x0:x0 + 28] = (96, 56, 160)             # than dien thoai tim
    f[14:46, x0 + 4:x0 + 24] = (255, 255, 255)      # man hinh
    f[16:22, x0 + 6:x0 + 22] = (130, 90, 190)
    for r, y in enumerate((50, 60, 70)):            # the tien te
        for c in range(4 - r % 2):
            x = 30 + c * 26 + r * 8
            f[y:y + 8, x:x + 20] = (238, 238, 238)
            f[y + 2:y + 6, x + 3:x + 3 + 8 + c] = (70, 70, 70)
    for x in range(8, 52, 3):                       # dong chu to ben trai
        f[36:44, x:x + 2] = (92, 40, 150)
    f[44:48, 8:30] = (92, 40, 150)
    return f


def beach():
    rng = np.random.default_rng(3)
    f = np.empty((H, W, 3), np.uint8)
    f[:42] = (92, 160, 224); f[42:62] = (35, 120, 170)
    f[62:] = np.clip(np.array([222, 200, 160]) + rng.integers(-12, 13, (H - 62, W, 1)), 0, 255)
    return f


def snow_with_walker():
    """Canh tuyet that: troi ghi, tuyet sang, nguoi mac do toi, cay. Sang nhung khong den muc 'trang tinh'."""
    rng = np.random.default_rng(5)
    f = np.empty((H, W, 3), np.uint8)
    for y in range(H):
        f[y] = (196 + y * .2, 203 + y * .2, 214 + y * .15) if y < 40 else (212 + (y - 40) * .1, 216 + (y - 40) * .1, 224 + (y - 40) * .1)
    f = np.clip(f.astype(int) + rng.integers(-3, 4, f.shape), 0, 255).astype(np.uint8)
    f[44:70, 90:100] = (40, 38, 52)
    f[30:46, 20:26] = (50, 62, 48)
    return f


def overcast_street():
    rng = np.random.default_rng(8)
    f = np.empty((H, W, 3), np.uint8)
    f[:30] = (205, 208, 212)
    f[30:] = np.clip(np.array([120, 118, 112]) + rng.integers(-40, 41, (H - 30, W, 1)), 0, 255)
    return f


def window_ok(d, a, b):
    return core.make_window_filter(d)(a, b)


class LightGraphic(unittest.TestCase):
    def test_white_promo_screen_is_a_graphic_not_footage(self):
        d = features([promo(i % 6) for i in range(40)])
        self.assertGreater(d["mean"].min(), core.LIGHT_MEAN, d["mean"].min())
        self.assertTrue(core.frame_flags(d)[1].all())
        self.assertFalse(window_ok(d, 1, 5))
        self.assertEqual(core.candidates(d, 2, step=.25, gap=1), [])
        self.assertTrue((core.quality(d) == 0).all())

    def test_one_white_frame_inside_a_clip_rejects_that_window_only(self):
        frames = [beach()] * 16 + [promo()] * 2 + [beach()] * 22
        d = features(frames)
        self.assertEqual(np.flatnonzero(core.frame_flags(d)[1]).tolist(), [16, 17])
        self.assertTrue(window_ok(d, 0.25, 3.0))
        self.assertFalse(window_ok(d, 3.0, 5.0))
        self.assertTrue(window_ok(d, 5.0, 8.0))

    def test_real_footage_stays_selectable(self):
        for name, f in (("beach", beach()), ("snow", snow_with_walker()), ("street", overcast_street())):
            d = features([f] * 40)
            self.assertFalse(core.frame_flags(d)[1].any(), name + " bi coi la do hoa: mean=%.0f flat=%.2f sat=%.3f" % (d["mean"][0], d["flat"][0], d["sat"][0]))
            self.assertTrue(window_ok(d, 1, 4), name)
            self.assertTrue(core.candidates(d, 2, step=.25, gap=1), name)

    def test_cache_without_saturation_keeps_old_behaviour(self):
        d = features([promo()] * 40)
        self.assertGreater(d["pal"].min(), 6, 'khung gia phai la loai ma luat cu bo sot')
        self.assertFalse(((d["pal"] <= 6) & (d["flat"] >= .8)).any())
        del d["sat"]
        self.assertFalse(core.frame_flags(d)[1].any())      # cache cu thieu so lieu: khong doan, khong loi
        d2 = features([promo()] * 40)
        d2["sat"] = d2["sat"][:5]
        self.assertFalse(core.frame_flags(d2)[1].any())

    def test_dark_title_rules_unchanged(self):
        card = np.zeros((H, W, 3), np.uint8)
        card[30:34, 50:110] = (235, 235, 235)
        d = features([card] * 12 + [beach()] * 28)
        flags = core.frame_flags(d)[1]
        self.assertTrue(flags[:12].all())
        self.assertFalse(flags[12:].any())

    def test_thresholds_have_margin_around_a_real_white_ad_frame(self):
        # Khung that cua quang cao app (nen trang, dien thoai tim, the tien te, chu Thai), thu nho 160x90:
        # mean 233, flat 0.80, sat 0.036 (do tu anh chup man hinh nguoi dung).
        self.assertLess(core.LIGHT_MEAN, 233 - 6)
        self.assertLess(core.LIGHT_FLAT, .80 - .12)
        self.assertGreater(core.LIGHT_SAT, .036 + .04)


if __name__ == "__main__":
    unittest.main()
