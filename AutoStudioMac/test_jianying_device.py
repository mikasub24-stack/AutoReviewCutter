# -*- coding: utf-8 -*-
"""Jianying: dung MA MAY THAT cua Jianying cai tren may (ten tep .pftconfig trong ParfaitServer) thay vi ma tu tao; loi 3512 co huong dan ro.
Khong goi mang: may chu Jianying GIA chay trong tien trinh."""
import json, os, sys, tempfile, time, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import requests
from requests.adapters import BaseAdapter
from subvoice import asr_cloud as A
from subvoice.store import Fatal

A._sleep = lambda sec, cancel: None

REAL = "3436405738204032"
OTHER = "1111222233334444"


def put(base, aid, ver, prod, name, age=0):
    d = os.path.join(base, "ParfaitServer", "settings", aid, "pft_%s_" % ver, prod)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, name)
    with open(p, "w") as f:
        f.write("{}")
    if age:
        t = time.time() - age
        os.utime(p, (t, t))
    return p


class Fake(BaseAdapter):
    def __init__(self, ret="3512"):
        super().__init__()
        self.ret, self.headers = ret, []

    def close(self):
        pass

    def send(self, req, **kw):
        self.headers.append({k.lower(): v for k, v in req.headers.items()})
        r = requests.Response()
        r.status_code = 200
        r._content = json.dumps({"ret": self.ret, "errmsg": "invalid subtitle device id"}).encode("utf-8")
        r.url, r.request = req.url, req
        return r


def session(ad):
    s = requests.Session()
    s.mount("https://", ad)
    s.mount("http://", ad)
    return s


class LocalId(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.base = self.t.name

    def tearDown(self):
        self.t.cleanup()

    def test_generated_id_follows_the_real_id_format_and_stays_the_same(self):
        f = os.path.join(self.base, "gen.txt")
        a = A.jy_generated_tdid(f, template=REAL)
        self.assertEqual(len(a), 16)
        self.assertTrue(a.isdigit())
        self.assertEqual(a[:3], REAL[:3])                                   # giu 3 so dau cua ma that
        self.assertNotEqual(a, REAL)                                        # khong sao chep ma that
        self.assertEqual(A.jy_generated_tdid(f, template=REAL), a)          # co dinh: lan sau doc lai tep
        self.assertEqual(open(f).read().strip(), a)

    def test_generated_id_without_a_real_one_is_still_16_digits(self):
        a = A.jy_generated_tdid(os.path.join(self.base, "g.txt"), template="")
        self.assertEqual((len(a), a.isdigit(), a[:3]), (16, True, "343"))

    def test_damaged_or_wrong_format_file_is_replaced(self):
        f = os.path.join(self.base, "g.txt")
        open(f, "w").write("123")
        a = A.jy_generated_tdid(f, template=REAL)
        self.assertEqual((len(a), a[:3]), (16, REAL[:3]))
        open(f, "w").write("9" * 16)                                        # 16 so nhung khac 3 so dau cua ma that
        b = A.jy_generated_tdid(f, template=REAL)
        self.assertEqual(b[:3], REAL[:3])

    def test_reads_the_id_from_the_file_name(self):
        put(self.base, "886", "8.9.0.13361", "pft_jianyingpro_0", REAL + ".pftconfig")
        self.assertEqual(A.jy_local_tdid(self.base), REAL)

    def test_newest_file_wins_across_versions(self):
        put(self.base, "886", "5.9.0.11632", "pft_jianyingpro_0", OTHER + ".pftconfig", age=3600)
        put(self.base, "886", "8.9.0.13361", "pft_jianyingpro_0", REAL + ".pftconfig")
        self.assertEqual(A.jy_local_tdid(self.base), REAL)

    def test_ignores_other_products_and_names_that_are_not_ids(self):
        put(self.base, "359289", "9.4.0.4015", "pft_capcutpc_0", OTHER + ".pftconfig")
        put(self.base, "886", "8.9.0.13361", "pft_jianyingpro_0", "abc.pftconfig")
        put(self.base, "886", "8.9.0.13361", "pft_jianyingpro_0", "123.pftconfig")                 # qua ngan
        put(self.base, "886", "8.9.0.13361", "pft_jianyingpro_0", REAL + ".txt")                   # sai duoi tep
        self.assertEqual(A.jy_local_tdid(self.base), "")

    def test_missing_folder_gives_empty(self):
        self.assertEqual(A.jy_local_tdid(os.path.join(self.base, "khong-co")), "")

    def test_env_override_points_to_the_folder(self):
        put(self.base, "886", "8.9.0.13361", "pft_jianyingpro_0", REAL + ".pftconfig")
        old = os.environ.get("AUTOSTUDIO_JIANYING_DIR")
        os.environ["AUTOSTUDIO_JIANYING_DIR"] = self.base
        try:
            self.assertEqual(A.jy_data_dir(), self.base)
            self.assertEqual(A.jy_local_tdid(), REAL)
        finally:
            if old is None:
                os.environ.pop("AUTOSTUDIO_JIANYING_DIR", None)
            else:
                os.environ["AUTOSTUDIO_JIANYING_DIR"] = old


class Fake3512For(BaseAdapter):
    """May chu gia: tu choi (3512) cac ma co trong `bad`, chap nhan ma khac. Ghi lai header va cac buoc."""

    def __init__(self, bad=()):
        super().__init__()
        self.bad, self.calls = set(bad), []

    def close(self):
        pass

    def reply(self, req, status, obj):
        r = requests.Response()
        r.status_code = status
        r._content = json.dumps(obj).encode("utf-8")
        r.url, r.request = req.url, req
        return r

    def send(self, req, **kw):
        h = {k.lower(): v for k, v in req.headers.items()}
        path = req.url.split("?")[0].split("lv-pc-api")[-1] if "lv-pc-api" in req.url else req.url.split("?")[0]
        self.calls.append((req.method, path, h.get("tdid")))
        if "/audio_subtitle/submit" in req.url:
            if h.get("tdid") in self.bad:
                return self.reply(req, 200, {"ret": "3512", "errmsg": "invalid subtitle device id"})
            return self.reply(req, 200, {"ret": "0", "data": {"id": "task1"}})
        if "/audio_subtitle/query" in req.url:
            return self.reply(req, 200, {"ret": "0", "data": {"utterances": [{"start_time": 0, "end_time": 900, "text": "xin chao"}]}})
        if "upload_sign" in req.url:
            return self.reply(req, 200, {"ret": "0", "data": {"access_key_id": "a", "secret_access_key": "b", "session_token": "c"}})
        if "ApplyUploadInner" in req.url:
            return self.reply(req, 200, {"Result": {"UploadAddress": {"StoreInfos": [{"StoreUri": "u", "Auth": "x", "UploadID": "i"}], "UploadHosts": ["up.example.test"]}}})
        if req.method == "PUT" and "partNumber" in req.url:
            return self.reply(req, 200, {"success": 0})
        return self.reply(req, 200, {"success": 0})


class Flow(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.keep = {k: os.environ.get(k) for k in ("AUTOSTUDIO_JIANYING_DIR", "AUTOSTUDIO_JIANYING_TDID_FILE")}
        os.environ["AUTOSTUDIO_JIANYING_DIR"] = os.path.join(self.t.name, "jy")
        os.environ["AUTOSTUDIO_JIANYING_TDID_FILE"] = os.path.join(self.t.name, "gen.txt")
        A._jy_state["win"] = None
        A._jy_state["said"] = set()
        self.keep_first = A.JY_GENERATED_FIRST
        A.JY_GENERATED_FIRST = True
        self.mp3 = os.path.join(self.t.name, "a.mp3")
        open(self.mp3, "wb").write(b"x" * 100)

    def tearDown(self):
        A.JY_GENERATED_FIRST = self.keep_first
        for k, v in self.keep.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        A._jy_state["win"] = None
        A._jy_state["said"] = set()
        self.t.cleanup()

    def real(self):
        put(os.path.join(self.t.name, "jy"), "886", "8.9.0.13361", "pft_jianyingpro_0", REAL + ".pftconfig")

    def run_one(self, ad, notes=None):
        jy = A.Jianying(session=session(ad))
        if notes is not None:
            jy.note = notes.append
        return jy, jy.transcribe(self.mp3)

    def test_generated_id_is_tried_first_and_used_when_accepted(self):
        self.real()
        ad = Fake3512For()
        notes = []
        jy, rows = self.run_one(ad, notes)
        self.assertEqual(rows[0]["text"], "xin chao")
        gen = A.jy_generated_tdid()
        sent = {c[2] for c in ad.calls if c[2]}
        self.assertEqual(sent, {gen})                                       # khong can dung toi ma that
        self.assertEqual(A._jy_state["win"][0], "tự tạo 16 số")
        self.assertTrue(any("tự tạo 16 số → ĐƯỢC" in n for n in notes))

    def test_rejected_generated_id_falls_back_to_the_real_one_and_remembers_it(self):
        self.real()
        gen = A.jy_generated_tdid(template=REAL)
        ad = Fake3512For(bad=[gen])
        notes = []
        jy, rows = self.run_one(ad, notes)
        self.assertEqual(rows[0]["text"], "xin chao")
        self.assertEqual(jy.tdid, REAL)
        self.assertEqual(A._jy_state["win"], ("thật của máy", REAL))
        self.assertTrue(any("tự tạo 16 số → bị từ chối" in n for n in notes))
        self.assertTrue(any("thật của máy → ĐƯỢC" in n for n in notes))
        # doan sau: chi dung ma da duoc chap nhan, khong thu lai ma bi tu choi
        ad2 = Fake3512For(bad=[gen])
        jy2, _ = self.run_one(ad2)
        self.assertEqual({c[2] for c in ad2.calls if c[2]}, {REAL})
        self.assertEqual(len([c for c in ad2.calls if "upload_sign" in c[1]]), 1)

    def test_rejected_id_is_not_resent_to_the_same_step(self):
        gen = A.jy_generated_tdid(template="")
        ad = Fake3512For(bad=[gen])
        with self.assertRaises(Fatal):
            self.run_one(ad)
        self.assertEqual(len([c for c in ad.calls if "audio_subtitle/submit" in c[1]]), 1)          # khong gui lai cung ma + khong 'chot' lai

    def test_all_rejected_without_jianying_tells_to_install_or_switch(self):
        gen = A.jy_generated_tdid(template="")
        with self.assertRaises(Fatal) as e:
            self.run_one(Fake3512For(bad=[gen]))
        m = str(e.exception)
        self.assertNotIsInstance(e.exception, A.ProviderRejected)           # khong phai «dung han» nhu ban 2.6.13
        self.assertIn("3512", m)
        self.assertIn("tự tạo 16 số", m)
        self.assertIn("Không tìm thấy Jianying", m)
        self.assertIn("CapCut / Bilibili", m)
        self.assertNotIn(gen, m)

    def test_all_rejected_with_real_one_says_even_the_real_id_failed(self):
        self.real()
        gen = A.jy_generated_tdid(template=REAL)
        with self.assertRaises(Fatal) as e:
            self.run_one(Fake3512For(bad=[gen, REAL]))
        m = str(e.exception)
        self.assertIn("tự tạo 16 số, thật của máy", m)
        self.assertIn("Dù đã dùng cả mã của Jianying", m)
        self.assertNotIn(REAL, m)

    def test_default_order_tries_the_real_id_first(self):
        import importlib
        src = open(A.__file__, encoding="utf-8").read()
        self.assertIn("JY_GENERATED_FIRST = False", src)
        self.real()
        A.JY_GENERATED_FIRST = False
        jy = A.Jianying(session=session(Fake3512For()))
        self.assertEqual([l for l, _ in jy.cands][0], "thật của máy")

    def test_real_first_when_the_switch_is_off(self):
        self.real()
        A.JY_GENERATED_FIRST = False
        jy = A.Jianying(session=session(Fake3512For()))
        self.assertEqual([l for l, _ in jy.cands], ["thật của máy", "tự tạo 16 số"])

    def test_without_jianying_only_the_generated_id_is_tried(self):
        jy = A.Jianying(session=session(Fake3512For()))
        self.assertEqual([l for l, _ in jy.cands], ["tự tạo 16 số"])

    def test_signature_is_computed_from_the_id_that_was_sent(self):
        ad = Fake()
        jy = A.Jianying(session=session(ad))
        with self.assertRaises(Fatal):
            jy._api("/lv/v1/upload_sign", {"biz": "pc-recognition"}, "xin quyền tải lên", ctype=False)
        h = ad.headers[0]
        self.assertEqual(h["tdid"], jy.tdid)
        want, _ = A.jy_sign("/lv/v1/upload_sign", jy.tdid, ts=h["device-time"])
        self.assertEqual(h["sign"], want)

    def test_other_error_codes_are_plain_errors_without_device_text(self):
        jy = A.Jianying(session=session(Fake(ret="1000")))
        with self.assertRaises(Fatal) as e:
            jy._api("/lv/v1/audio_subtitle/submit", {}, "gửi yêu cầu nhận dạng")
        self.assertNotIsInstance(e.exception, A.JianyingDevice)
        self.assertNotIn("mã máy", str(e.exception))


if __name__ == "__main__":
    unittest.main()
