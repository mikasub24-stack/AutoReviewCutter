"""Ô «Video gốc → Tốc độ» của trang Lồng tiếng CapCut: đặt tốc độ lên clip video chính (project CapCut) hoặc lên clip trong Edit,
giọng đọc + phụ đề dời theo. 1.00 = không đụng gì."""
import copy, json, shutil, subprocess, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

import align
import edit_render
import local_align
import projects

US = 1_000_000


def seg(sid, start, dur, src, speed=1.0, mat="mv", refs=()):
    return {"id": sid, "material_id": mat, "target_timerange": {"start": start, "duration": dur},
            "source_timerange": {"start": src, "duration": round(dur * speed)}, "speed": speed, "volume": 1.0, "extra_material_refs": list(refs)}


def draft():
    return {"duration": 15 * US,
            "materials": {"videos": [{"id": "mv", "type": "video", "path": "/v.mp4"}, {"id": "mp", "type": "photo", "path": "/p.png"}],
                          "speeds": [{"id": "sp1", "speed": 1.0, "mode": 0, "curve_speed": None, "type": "speed"},
                                     {"id": "sp2", "speed": 1.0, "mode": 0, "curve_speed": None, "type": "speed"}]},
            "tracks": [{"type": "video", "id": "t1", "name": "", "segments": [seg("a", 0, 10 * US, 0, refs=["sp1"]), seg("b", 10 * US, 5 * US, 20 * US, refs=["sp2"])]},
                       {"type": "text", "id": "t2", "name": "chu", "segments": [{"id": "x", "material_id": "tx", "target_timerange": {"start": 4 * US, "duration": 2 * US}}]},
                       {"type": "text", "id": "t3", "name": "chu sau", "segments": [{"id": "y", "material_id": "ty", "target_timerange": {"start": 12 * US, "duration": 2 * US}}]}]}


def main(d):
    return d["tracks"][0]["segments"]


class SetMainSpeed(unittest.TestCase):
    def test_slowing_stretches_each_clip_and_ripples_the_rest(self):
        d = draft()
        r = align.set_main_speed(d, .5)
        a, b = main(d)
        self.assertEqual((r["segments"], r["changed"]), (2, True))
        self.assertEqual((a["target_timerange"]["start"], a["target_timerange"]["duration"]), (0, 20 * US))
        self.assertEqual((b["target_timerange"]["start"], b["target_timerange"]["duration"]), (20 * US, 10 * US))
        self.assertEqual((a["source_timerange"]["start"], a["source_timerange"]["duration"]), (0, 10 * US))     # nguon khong doi: chi chay cham hon
        self.assertEqual((b["source_timerange"]["start"], b["source_timerange"]["duration"]), (20 * US, 5 * US))
        self.assertAlmostEqual(a["speed"], .5, places=6)
        self.assertAlmostEqual(b["speed"], .5, places=6)
        speeds = {m["id"]: m["speed"] for m in d["materials"]["speeds"]}
        self.assertAlmostEqual(speeds["sp1"], .5, places=6)                                                      # «Tốc độ» hiện đúng trong CapCut
        self.assertAlmostEqual(speeds["sp2"], .5, places=6)
        t = {s["id"]: s["target_timerange"] for tr in d["tracks"][1:] for s in tr["segments"]}
        self.assertEqual((t["x"]["start"], t["x"]["duration"]), (8 * US, 4 * US))                                # chu theo hinh
        self.assertEqual((t["y"]["start"], t["y"]["duration"]), (24 * US, 4 * US))
        self.assertEqual(d["duration"], 30 * US)
        self.assertAlmostEqual(r["added"], 15., places=6)

    def test_speeding_up_shrinks_and_back_to_one_restores_the_original(self):
        d, o = draft(), draft()
        align.set_main_speed(d, 2.0)
        a, b = main(d)
        self.assertEqual((a["target_timerange"]["duration"], b["target_timerange"]["start"], b["target_timerange"]["duration"]), (5 * US, 5 * US, int(2.5 * US)))
        self.assertEqual(d["duration"], int(7.5 * US))
        align.set_main_speed(d, 1.0)
        self.assertEqual([s["target_timerange"] for s in main(d)], [s["target_timerange"] for s in main(o)])
        self.assertEqual([s["source_timerange"] for s in main(d)], [s["source_timerange"] for s in main(o)])
        self.assertEqual(d["duration"], o["duration"])

    def test_running_twice_with_the_same_speed_changes_nothing(self):
        d = draft()
        align.set_main_speed(d, .8)
        once = copy.deepcopy(d)
        r = align.set_main_speed(d, .8)
        self.assertEqual((r["changed"], r["segments"]), (False, 0))
        self.assertEqual(d, once)                                                                                # chen lai TTS khong lam video cham them 0.8 x 0.8

    def test_clip_already_at_another_speed_is_set_not_multiplied(self):
        d = draft()
        a = main(d)[0]
        a["speed"], a["source_timerange"]["duration"] = .8, 8 * US                                               # 8 giay nguon chay 0.8x = 10 giay tren timeline
        d["materials"]["speeds"][0]["speed"] = .8
        align.set_main_speed(d, 1.6)
        a = main(d)[0]
        self.assertEqual(a["target_timerange"]["duration"], 5 * US)                                              # 8 / 1.6
        self.assertAlmostEqual(a["speed"], 1.6, places=6)

    def test_photo_and_cover_bar_follow_without_error(self):
        d = draft()
        d["tracks"][0]["segments"].append(seg("p", 15 * US, 3 * US, 0, mat="mp"))
        d["tracks"].append({"type": "video", "id": "t9", "name": "TTS_CapCut_che", "segments": [seg("bar", 2 * US, 8 * US, 0, mat="mv")]})
        d["duration"] = 18 * US
        align.set_main_speed(d, .5)
        photo = [s for s in main(d) if s["id"] == "p"][0]
        self.assertEqual((photo["target_timerange"]["start"], photo["target_timerange"]["duration"]), (30 * US, 3 * US))      # anh doi cho, khong doi do dai
        bar = d["tracks"][-1]["segments"][0]["target_timerange"]
        self.assertEqual((bar["start"], bar["duration"]), (4 * US, 16 * US))

    def test_overlapping_clips_on_one_track_do_not_break_the_project(self):
        d = draft()
        main(d)[1]["target_timerange"] = {"start": 8 * US, "duration": 5 * US}
        r = align.set_main_speed(d, .5)
        self.assertGreaterEqual(r["segments"], 1)
        for s in main(d):
            self.assertGreater(s["target_timerange"]["duration"], 0)

    def test_no_video_track_is_a_quiet_no_op(self):
        d = {"duration": 0, "materials": {}, "tracks": [{"type": "text", "id": "t", "name": "x", "segments": []}]}
        self.assertEqual(align.set_main_speed(d, .5)["changed"], False)

    def test_speed_is_clamped_to_capcut_range(self):
        d = draft()
        align.set_main_speed(d, .01)
        self.assertAlmostEqual(main(d)[0]["speed"], .1, places=6)


class InsertIntoProject(unittest.TestCase):
    def project(self, folder):
        f = Path(folder) / "draft_content.json"
        f.write_text(json.dumps(draft()), encoding="utf-8")
        return dict(path=str(folder), name="p"), f

    def frag(self, *a, **k):
        return {"materials": {"audios": [{"id": "au", "type": "extract_music", "path": "/v.wav"}]},
                "tracks": [{"type": "audio", "id": "ta", "name": "TTS_CapCut", "segments": [{"id": "s", "material_id": "au", "target_timerange": {"start": 5 * US, "duration": 2 * US}}]}],
                "duration": 7 * US}

    def test_insert_sets_the_speed_on_disk_and_keeps_a_backup(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(projects, "_build_fragment", self.frag):
            proj, f = self.project(folder)
            logs = []
            projects.insert_audio(proj, [dict(file="/v.wav", pos=5., dur=2.)], log=logs.append, vspeed=.8)
            d = json.loads(f.read_text("utf-8"))
            a, b = main(d)
            self.assertAlmostEqual(a["speed"], .8, places=6)
            self.assertEqual(a["target_timerange"]["duration"], round(10 * US / .8))
            self.assertTrue(any("tốc độ video gốc = 0.80x" in x for x in logs), logs)
            self.assertTrue(any(p.name.startswith("draft_content.json.bak") for p in Path(folder).iterdir()), list(Path(folder).iterdir()))
            ids = [t["id"] for t in d["tracks"]]
            self.assertIn("ta", ids)                                                                              # giong van duoc chen
            logs.clear()
            projects.insert_audio(proj, [dict(file="/v.wav", pos=5., dur=2.)], log=logs.append, vspeed=.8)       # chen lan nua: khong cham them
            d2 = json.loads(f.read_text("utf-8"))
            self.assertAlmostEqual(main(d2)[0]["speed"], .8, places=6)
            self.assertEqual(main(d2)[0]["target_timerange"], a["target_timerange"])
            self.assertTrue(any("giữ nguyên" in x for x in logs), logs)

    def test_no_speed_given_leaves_the_video_alone(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(projects, "_build_fragment", self.frag):
            proj, f = self.project(folder)
            projects.insert_audio(proj, [dict(file="/v.wav", pos=5., dur=2.)])
            d = json.loads(f.read_text("utf-8"))
            self.assertEqual([s["target_timerange"] for s in main(d)], [s["target_timerange"] for s in main(draft())])
            self.assertEqual([s["speed"] for s in main(d)], [1.0, 1.0])


class LocalEdit(unittest.TestCase):
    def setUp(self):
        self.ff = shutil.which("ffmpeg")
        self.assertIsNotNone(self.ff, "CI requires FFmpeg")
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self.src = self.folder / "goc.mp4"
        subprocess.run([self.ff, "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=25", "-f", "lavfi", "-i", "sine=frequency=300:sample_rate=48000",
                        "-t", "6", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(self.src)], check=True, timeout=30)

    def tearDown(self):
        self.tmp.cleanup()

    def test_clip_speed_is_written_when_nothing_needs_stretching(self):
        with patch("audio.ffmpeg", return_value=self.ff):
            media = local_align.probe(str(self.src))
            timing = local_align.plan([dict(n=1, start=1., end=3., dur=1., text="a")], media["dur"] / .5)
            self.assertEqual(timing["stretched"], 0)
            picture, info = local_align.finish(str(self.src), media, timing, str(self.folder), lambda p, t: None, lambda: False, speed=.5)
            self.assertEqual(picture, str(self.src))                                                              # khong dung lai hinh: nhanh, khong nen lai
            voice = self.folder / "v.wav"
            voice.write_bytes(b"")
            draft_file = local_align.write_draft(str(self.folder), picture, info, str(voice), 2., timing["cues"], .25, 1., speed=.5)
        doc = json.loads(Path(draft_file).read_text("utf-8"))
        clip = doc["clips"][0]
        self.assertEqual(clip["speed"], .5)
        self.assertAlmostEqual(edit_render.amount(clip), media["dur"] / .5, places=2)                             # Edit: clip dai gap doi
        doc2 = json.loads(Path(local_align.write_draft(str(self.folder), picture, info, str(voice), 2., [], .25, 1.)).read_text("utf-8"))
        self.assertNotIn("speed", doc2["clips"][0])                                                               # 1.00 = ban dung nhu cu

    def test_stretching_on_top_of_a_slower_video_bakes_the_speed_into_the_picture(self):
        with patch("audio.ffmpeg", return_value=self.ff):
            media = local_align.probe(str(self.src))
            speed = .8
            sdur = media["dur"] / speed
            cues = [dict(n=1, start=1.25, end=2.25, dur=2.1, text="a"), dict(n=2, start=2.5, end=3.75, dur=1., text="b")]                 # mốc đã theo video đã chậm 0.8x (SRT lấy sau khi chỉnh tốc độ)
            timing = local_align.plan(cues, sdur)
            self.assertGreater(timing["stretched"], 0)
            self.assertGreater(timing["duration"], sdur)
            picture, info = local_align.finish(str(self.src), media, timing, str(self.folder), lambda p, t: None, lambda: False, speed=speed)
            self.assertNotEqual(picture, str(self.src))
            real = local_align.probe(picture)
        self.assertAlmostEqual(real["dur"], timing["duration"], delta=.25)                                        # hinh moi dai dung bang timeline (da chia toc do + keo them)
        # noi dung: truoc cau dau (1.25 giay) video chay 0.8x → o giay 0.5 cua hinh moi la khung giay 0.4 cua nguon (khong phai giay 0.5)
        got = self.frame(picture, .5)
        self.assertLess(self.gap(got, self.frame(str(self.src), .4)), self.gap(got, self.frame(str(self.src), .5)) * .6)
        self.assertLess(self.gap(got, self.frame(str(self.src), .4)), 6.0)
        items = timing["items"]                                                                                   # doan CUOI (khong keo): cho bat dau doc nguon phai la a * toc do, khong phai a
        a, b, f = items[-1]
        start_out = sum((y - x) / 1e6 / g for x, y, g in items[:-1])
        self.assertEqual(f, 1.)
        self.assertGreater((b - a) / 1e6, 1.0)
        t_out = start_out + .6
        want = a / 1e6 * speed + .6 * speed
        got = self.frame(picture, t_out)
        self.assertLess(self.gap(got, self.frame(str(self.src), want)), self.gap(got, self.frame(str(self.src), a / 1e6 + .6)) * .6)
        self.assertLess(self.gap(got, self.frame(str(self.src), want)), 8.0)

    def frame(self, path, t):
        import numpy as np
        from PIL import Image
        png = self.folder / ("f_%s_%s.png" % (Path(path).stem, ("%.2f" % t).replace(".", "_")))
        subprocess.run([self.ff, "-y", "-v", "error", "-ss", "%.3f" % t, "-i", str(path), "-frames:v", "1", "-vf", "scale=320:180", str(png)], check=True)
        return np.asarray(Image.open(png).convert("RGB"), dtype=np.float32)

    @staticmethod
    def gap(a, b):
        import numpy as np
        return float(np.abs(a - b).mean())

    def test_speed_one_keeps_the_exact_old_picture_pipeline(self):
        with patch("audio.ffmpeg", return_value=self.ff):
            media = local_align.probe(str(self.src))
            timing = local_align.plan([dict(n=1, start=1., end=1.8, dur=2.1, text="a"), dict(n=2, start=2., end=3., dur=1., text="b")], media["dur"])
            picture, info = local_align.finish(str(self.src), media, timing, str(self.folder), lambda p, t: None, lambda: False)
            real = local_align.probe(picture)
        self.assertAlmostEqual(real["dur"], timing["duration"], delta=.25)


class UiWiring(unittest.TestCase):
    """App can not be built without Tk here; check the wiring in source (the Windows smoke test builds the real window)."""

    def setUp(self):
        self.src = (Path(__file__).parent / "app.py").read_text("utf-8")

    def test_video_speed_box_is_an_editable_step_entry_saved_in_settings(self):
        self.assertNotIn('label(r, "1.00", DIM)', self.src)
        self.assertIn('self.step_entry(r, self.v_vspd, 0.05, 0.1, 4.0, "%.2f")', self.src)
        self.assertIn("vspeed=self.video_speed()", self.src)
        self.assertIn('"vspeed": 1.0', self.src)

    def test_speed_reaches_both_flows_and_cues_are_rescaled_once(self):
        self.assertEqual(self.src.count("vspeed=vs if vs != 1.0 else None"), 2)                                    # chen giong + chi chu
        self.assertIn('speed=vs,stretch=timing["items"] if timing["stretched"] else None,voice_rate=spd)', self.src)
        self.assertNotIn('start=c["start"] / vs', self.src)                                                       # SRT da theo video da doi toc do: KHONG chia them lan nua
        self.assertNotIn('end=c["end"] / vs', self.src)
        self.assertIn('if mode in ("insert", "edit", "edit_align") else 1.0', self.src)


if __name__ == "__main__":
    unittest.main()
