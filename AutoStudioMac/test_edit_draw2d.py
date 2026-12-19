"""Ve 2D (2.6.27), phan thuan: hinh moi, to mau chuyen, net ve tay (loc diem, lam muot, hop lop), copy / dan thuoc tinh, xuat khop khung xem."""
import math, os, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ["AUTOSTUDIO_SHAPES_DIR"] = tempfile.mkdtemp(prefix="draw2d-")
import edit_shapes as S
import edit_attrs

NEW = ("heart", "bubble", "cloud", "hexagon", "pentagon", "diamond", "plus", "bolt", "check", "ring", "moon", "star6")


def px(im, x, y):
    return im.getpixel((x, y))


class Shapes(unittest.TestCase):
    def test_catalogue_has_the_new_shapes_and_free_is_not_pickable(self):
        ids = [i for _, i in S.SHAPES]
        for t in NEW:
            self.assertIn(t, ids)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(len(ids), 22)
        self.assertNotIn(S.FREE, ids)
        self.assertNotIn(S.FREE_NAME, S.NAMES)
        self.assertEqual(S.IDS[S.FREE], S.FREE_NAME)
        with self.assertRaises(ValueError):
            S.new(S.FREE)

    def test_every_new_shape_fills_its_box_and_stays_inside(self):
        for t in NEW:
            im = S.render(S.new(t), 200, 160, 720)
            self.assertEqual(im.size, (200, 160), t)
            bb = im.getchannel("A").getbbox()
            self.assertIsNotNone(bb, t)
            self.assertLessEqual(bb[0], 6, t)
            self.assertLessEqual(bb[1], 6, t)
            self.assertGreaterEqual(bb[2], 194 if t != "star6" else 170, t)
            self.assertGreaterEqual(bb[3], 154, t)

    def test_new_shapes_are_not_blobs_or_empty(self):
        cover = {}
        for t in NEW:
            if t == "check":
                continue
            a = S.render(S.new(t), 120, 120, 720).getchannel("A")
            cover[t] = sum(1 for v in a.getdata() if v > 128) / 14400
        self.assertGreater(cover["heart"], .45)
        self.assertLess(cover["ring"], .75)                                         # co lo o giua
        self.assertEqual(S.render(S.new("ring"), 120, 120, 720).getpixel((60, 60))[3], 0)
        self.assertLess(cover["moon"], .6)                                          # khuyet: it hon hinh tron (.785)
        self.assertGreater(cover["hexagon"], .6)
        self.assertLess(cover["plus"], .7)
        self.assertEqual(S.render(S.new("plus"), 120, 120, 720).getpixel((5, 5))[3], 0)   # goc trong suot
        self.assertEqual(S.render(S.new("diamond"), 120, 120, 720).getpixel((3, 3))[3], 0)

    def test_heart_is_symmetric_and_has_a_dip(self):
        im = S.render(S.new("heart"), 160, 160, 720).getchannel("A")
        self.assertEqual(im.getpixel((80, 4)) < 128, True)                           # long lom o giua dinh
        asym = sum(abs(im.getpixel((x, y)) - im.getpixel((159 - x, y))) for x in range(0, 80, 4) for y in range(0, 160, 4))
        self.assertLess(asym / (20 * 40), 12)

    def test_check_is_a_stroke_and_follows_width(self):
        thin = S.render({"t": "check", "fill": "#00ff00", "lw": 1}, 120, 100, 400).getchannel("A")
        thick = S.render({"t": "check", "fill": "#00ff00", "lw": 6}, 120, 100, 400).getchannel("A")
        n = lambda a: sum(1 for v in a.getdata() if v > 128)
        self.assertGreater(n(thick), n(thin) * 2.5)
        self.assertEqual(S.render({"t": "check", "fill": "#00ff00", "lw": 3}, 120, 100, 400).getpixel((5, 5))[3], 0)
        self.assertTrue(S.visible({"t": "check", "fill": "#00ff00", "lw": 3}))
        self.assertFalse(S.visible({"t": "check", "fill": "#00ff00", "lw": 0}))
        self.assertFalse(S.visible({"t": "check", "lw": 3}))

    def test_outline_on_new_polygon_shapes(self):
        im = S.render({"t": "hexagon", "fill": "#ff0000", "line": "#ffffff", "lw": 2}, 200, 160, 800)
        self.assertEqual(px(im, 100, 80)[:3], (255, 0, 0))
        cx = [px(im, x, 80) for x in range(0, 30)]
        self.assertTrue(any(c[:3] == (255, 255, 255) and c[3] == 255 for c in cx), cx)


class Gradient(unittest.TestCase):
    def test_horizontal_runs_from_first_to_second_colour(self):
        im = S.render({"t": "rect", "fill": "#ff0000", "fill2": "#0000ff", "gdir": "h"}, 100, 40, 400)
        l, r, m = px(im, 0, 20), px(im, 99, 20), px(im, 50, 20)
        self.assertGreater(l[0], 240)
        self.assertLess(l[2], 15)
        self.assertGreater(r[2], 240)
        self.assertLess(r[0], 15)
        self.assertTrue(100 < m[0] < 155 and 100 < m[2] < 155, m)
        self.assertEqual(px(im, 10, 5)[:3] == px(im, 10, 35)[:3], True)                # ngang: cot nao cung cung mau

    def test_vertical_diagonal_and_radial(self):
        v = S.render({"t": "rect", "fill": "#ff0000", "fill2": "#0000ff", "gdir": "v"}, 40, 100, 400)
        self.assertGreater(px(v, 20, 0)[0], 240)
        self.assertGreater(px(v, 20, 99)[2], 240)
        self.assertEqual(px(v, 3, 50)[:3], px(v, 36, 50)[:3])
        d1 = S.render({"t": "rect", "fill": "#ff0000", "fill2": "#0000ff", "gdir": "d1"}, 100, 100, 400)
        self.assertGreater(px(d1, 0, 0)[0], 240)
        self.assertGreater(px(d1, 99, 99)[2], 240)
        d2 = S.render({"t": "rect", "fill": "#ff0000", "fill2": "#0000ff", "gdir": "d2"}, 100, 100, 400)
        self.assertGreater(px(d2, 0, 99)[0], 240)
        self.assertGreater(px(d2, 99, 0)[2], 240)
        r = S.render({"t": "rect", "fill": "#ff0000", "fill2": "#0000ff", "gdir": "r"}, 101, 101, 400)
        self.assertGreater(px(r, 50, 50)[0], 240)
        self.assertGreater(px(r, 0, 0)[2], 240)

    def test_gradient_keeps_the_shape_edges_and_outline_on_top(self):
        im = S.render({"t": "ellipse", "fill": "#ff0000", "fill2": "#ffff00", "gdir": "h", "line": "#000000", "lw": 3}, 160, 100, 400)
        self.assertEqual(px(im, 0, 0)[3], 0)
        self.assertEqual(px(im, 80, 50)[3], 255)
        edge = [px(im, x, 50) for x in range(0, 8)]
        self.assertTrue(any(c[:3] == (0, 0, 0) and c[3] == 255 for c in edge), edge)

    def test_normalize_gradient_rules(self):
        self.assertNotIn("fill2", S.normalize({"t": "rect", "fill2": "#00ff00"}))                      # khong co mau nen thi bo
        self.assertNotIn("fill2", S.normalize({"t": "line", "fill": "#ff0000", "fill2": "#00ff00"}))    # net chi mot mau
        n = S.normalize({"t": "rect", "fill": "#ff0000", "fill2": "xanh lá", "gdir": "zzz"})
        self.assertEqual((n["fill2"], n["gdir"]), ("#43a047", "h"))
        self.assertNotIn("gdir", S.normalize({"t": "rect", "fill": "#ff0000"}))

    def test_fields_roundtrip_with_gradient(self):
        sh = S.normalize({"t": "heart", "fill": "#fdd835", "fill2": "#e53935", "gdir": "d1", "lw": 0})
        v = S.field_values(sh)
        self.assertEqual((v["shp_fill2"], v["shp_gdir"], v["shp_t"]), ("Đỏ", "Chéo ↘", "Trái tim"))
        back = S.apply_fields(sh, {"t": v["shp_t"], "fill": v["shp_fill"], "fill2": v["shp_fill2"], "gdir": v["shp_gdir"], "line": v["shp_line"], "lw": v["shp_lw"], "rad": v["shp_rad"]})
        self.assertEqual(back, sh)
        with self.assertRaises(ValueError):
            S.apply_fields(sh, {"t": "Trái tim", "fill": "Không", "fill2": "Đỏ", "gdir": "Ngang", "line": "Trắng", "lw": "2"})
        with self.assertRaises(ValueError):
            S.apply_fields(sh, {"t": "Trái tim", "fill": "Đỏ", "fill2": "Xanh lá", "gdir": "Xoắn ốc", "line": "Không", "lw": "0"})
        clear = S.apply_fields(sh, {"t": "Trái tim", "fill": "Đỏ", "fill2": "Không", "gdir": "Ngang", "line": "Không", "lw": "0"})
        self.assertNotIn("fill2", clear)


class Pen(unittest.TestCase):
    def wave(self, n=200):
        return [(0.2 + 0.3 * i / n, 0.5 + 0.2 * math.sin(i / n * 6.28)) for i in range(n + 1)]

    def test_simplify_and_smooth(self):
        line = [(i, 0.0) for i in range(100)]
        self.assertEqual(S.simplify(line, 0.5), [(0, 0.0), (99, 0.0)])
        zig = [(0, 0), (5, 5), (10, 0)]
        self.assertEqual(S.simplify(zig, 1), zig)
        self.assertEqual(S.simplify([(1, 1)], 1), [(1, 1)])
        sm = S.smooth([(0, 0), (10, 10), (20, 0)], 2)
        self.assertEqual((sm[0], sm[-1]), ((0, 0), (20, 0)))
        self.assertGreater(len(sm), 3)
        self.assertLess(max(y for _, y in sm), 10)                                    # goc bi bo tron

    def test_fit_stroke_builds_a_free_layer(self):
        sh, g = S.fit_stroke(self.wave(), 1280, 720, "#e53935", 2)
        self.assertEqual(sh["t"], S.FREE)
        self.assertTrue(10 < len(sh["pts"]) < 200)                                    # da loc bot diem
        self.assertTrue(all(0 <= x <= 1 and 0 <= y <= 1 for x, y in sh["pts"]))
        self.assertAlmostEqual(g["x"], 0.35, places=2)
        self.assertAlmostEqual(g["y"], 0.5, places=1)
        self.assertGreater(g["w"], 0.3)
        self.assertLess(g["w"], 0.33)
        self.assertTrue(S.visible(sh))
        self.assertEqual(S.IDS[sh["t"]], S.FREE_NAME)
        self.assertEqual(S.normalize(sh), sh)

    def test_rendered_stroke_lands_where_the_pen_went(self):
        pts = self.wave()
        W, H = 1280, 720
        sh, g = S.fit_stroke(pts, W, H, "#e53935", 2)
        ww, hh = max(2, int(g["w"] * W) // 2 * 2), max(2, int(g["h"] * H) // 2 * 2)
        im = S.render(sh, ww, hh, H)
        a = im.getchannel("A")
        x0 = int(g["x"] * W - ww / 2)
        y0 = int(g["y"] * H - hh / 2)
        hit = 0
        for fx, fy in pts[::10]:
            ax, ay = round(fx * W) - x0, round(fy * H) - y0
            near = max(a.getpixel((min(ww - 1, max(0, ax + dx)), min(hh - 1, max(0, ay + dy)))) for dx in (-3, 0, 3) for dy in (-3, 0, 3))
            hit += near > 200
        self.assertGreaterEqual(hit, len(pts[::10]) - 1)
        bb = a.getbbox()
        self.assertLessEqual(bb[0], 3)                                                  # hop khit net: khong bi cat, khong thua nhieu
        self.assertGreaterEqual(bb[2], ww - 3)

    def test_wider_pen_gets_a_bigger_box_and_is_never_clipped(self):
        _, thin = S.fit_stroke(self.wave(), 1280, 720, "#00ff00", 0.5)
        sh, thick = S.fit_stroke(self.wave(), 1280, 720, "#00ff00", 6)
        self.assertGreater(thick["w"], thin["w"])
        self.assertGreater(thick["h"], thin["h"])
        ww, hh = int(thick["w"] * 1280) // 2 * 2, int(thick["h"] * 720) // 2 * 2
        a = S.render(sh, ww, hh, 720).getchannel("A")
        edge = [a.getpixel((0, y)) for y in range(hh)] + [a.getpixel((ww - 1, y)) for y in range(hh)] + [a.getpixel((x, 0)) for x in range(ww)] + [a.getpixel((x, hh - 1)) for x in range(ww)]
        self.assertLess(max(edge), 120)                                                # vien hop trong suot: net khong cham mep

    def test_dot_and_straight_lines(self):
        sh, g = S.fit_stroke([(0.5, 0.5), (0.5, 0.5)], 1280, 720, "#ff0000", 2)
        im = S.render(sh, max(2, int(g["w"] * 1280) // 2 * 2), max(2, int(g["h"] * 720) // 2 * 2), 720)
        self.assertEqual(im.getpixel((im.width // 2, im.height // 2))[3], 255)          # cham mot cai: co dau cham
        self.assertLess(g["w"], 0.05)
        h, gh = S.fit_stroke([(0.2, 0.5), (0.8, 0.5)], 1280, 720, "#ff0000", 1)
        self.assertGreater(gh["w"], 0.55)
        self.assertLess(gh["h"], 0.04)
        self.assertTrue(S.visible(h))
        v, gv = S.fit_stroke([(0.5, 0.1), (0.5, 0.9)], 1280, 720, "#ff0000", 1)
        self.assertLess(gv["w"], 0.04)
        self.assertGreater(gv["h"], 0.7)

    def test_long_stroke_is_capped_and_empty_is_refused(self):
        pts = [(0.5 + 0.4 * math.cos(i / 40), 0.5 + 0.4 * math.sin(i / 37 + (i % 5) * 0.01)) for i in range(20000)]
        sh, _ = S.fit_stroke(pts, 1280, 720, "#ff0000", 1)
        self.assertLessEqual(len(sh["pts"]), S.MAX_PTS)
        with self.assertRaises(ValueError):
            S.fit_stroke([], 1280, 720, "#ff0000", 1)
        with self.assertRaises(ValueError):
            S.normalize({"t": "free", "fill": "#ff0000", "lw": 1})
        with self.assertRaises(ValueError):
            S.normalize({"t": "free", "fill": "#ff0000", "lw": 1, "pts": [[0, 0]] * (S.MAX_PTS + 1)})

    def test_free_fields_keep_the_stroke(self):
        sh, _ = S.fit_stroke(self.wave(), 1280, 720, "#e53935", 2)
        v = S.field_values(sh)
        self.assertEqual(v["shp_t"], S.FREE_NAME)
        back = S.apply_fields(sh, {"t": v["shp_t"], "fill": "Xanh dương", "line": "Không", "lw": "3"})
        self.assertEqual(back["t"], S.FREE)
        self.assertEqual(back["pts"], sh["pts"])
        self.assertEqual((back["fill"], back["lw"]), ("#1e88e5", 3.0))

    def test_materialize_renders_free_stroke_at_export_size(self):
        import edit_render as core
        sh, g = S.fit_stroke(self.wave(), 1280, 720, "#e53935", 2)
        lay = dict(kind="image", path="x.png", shape=sh, start=0, end=3, x=g["x"], y=g["y"], w=g["w"], h=g["h"])
        out = S.materialize([lay], 1920, 1080, core.rect)
        self.assertTrue(os.path.isfile(out[0]["path"]))
        from PIL import Image
        im = Image.open(out[0]["path"])
        self.assertEqual(im.size, core.rect(lay, 1920, 1080, False)[2:])
        self.assertIsNotNone(im.getchannel("A").getbbox())


class Attrs(unittest.TestCase):
    def test_copy_paste_carries_gradient_between_fill_shapes(self):
        src = {"kind": "image", "shape": S.normalize({"t": "heart", "fill": "#fdd835", "fill2": "#e53935", "gdir": "d1", "lw": 0}), "start": 0, "end": 3}
        dst = {"kind": "image", "shape": S.new("star"), "start": 0, "end": 3}
        snap = edit_attrs.copy_attrs("layers", src)
        new = edit_attrs.paste_attrs(snap, "layers", dst)
        self.assertEqual(new["shape"]["t"], "star")                                    # van la sao
        self.assertEqual((new["shape"]["fill"], new["shape"]["fill2"], new["shape"]["gdir"]), ("#fdd835", "#e53935", "d1"))

    def test_pasting_gradient_onto_a_line_drops_it(self):
        src = {"kind": "image", "shape": S.normalize({"t": "heart", "fill": "#fdd835", "fill2": "#e53935", "gdir": "d1", "lw": 0}), "start": 0, "end": 3}
        dst = {"kind": "image", "shape": S.new("line"), "start": 0, "end": 3}
        new = edit_attrs.paste_attrs(edit_attrs.copy_attrs("layers", src), "layers", dst)
        self.assertEqual(new["shape"]["t"], "line")
        self.assertNotIn("fill2", new["shape"])


if __name__ == "__main__":
    unittest.main()
