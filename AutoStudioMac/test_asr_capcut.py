"""Kiem tra luong «Lay sub CapCut» (subvoice/asr_cloud.CapCut) voi may chu CapCut GIA chay trong tien trinh (khong goi mang):
tai len -> xin tac vu -> hoi ket qua; thu lai khi 5xx; bao loi ro khi may chu tu choi; ghi tep chan doan khong chua khoa."""
import json, os, sys, tempfile, unittest, zlib
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import requests
from requests.adapters import BaseAdapter
from subvoice import asr_cloud as A
from subvoice.store import Cancelled, Fatal

A._sleep = lambda sec, cancel: None            # khong cho that


class FakeCapCut(BaseAdapter):
    def __init__(self, mode="ok"):
        super().__init__()
        self.mode, self.calls, self.got, self.poll = mode, [], {}, 0
        self.fail_transfer = 1 if mode == "flaky_upload" else 0

    def close(self):
        pass

    def reply(self, req, status, obj):
        r = requests.Response()
        r.status_code = status
        r._content = (obj if isinstance(obj, bytes) else json.dumps(obj).encode("utf-8"))
        r.url, r.request = req.url, req
        r.headers["Content-Type"] = "application/json"
        return r

    def send(self, req, **kw):
        u = urlsplit(req.url)
        body = req.body
        if body is not None and not isinstance(body, (bytes, str)):
            body = b"".join(body)                   # than gui theo manh (_Body) -> ghep lai
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.calls.append((req.method, u.netloc, u.path))
        h = {k.lower(): v for k, v in req.headers.items()}
        q = parse_qs(u.query)
        if u.path == "/lv/v1/upload_sign":
            assert h.get("sign") and h.get("tdid") and h.get("appvr"), h
            return self.reply(req, 200, {"ret": "0", "data": {"domain": "vod.fake.test", "access_key_id": "AKIAFAKE", "secret_access_key": "SECRETFAKE12345", "session_token": "SESSIONTOKENFAKE9876", "space_name": "sp"}})
        if u.netloc == "vod.fake.test" and q.get("Action") == ["ApplyUploadInner"]:
            assert "x-amz-security-token" in h and "AWS4-HMAC-SHA256" in h.get("authorization", ""), h
            return self.reply(req, 200, {"Result": {"InnerUploadAddress": {"UploadNodes": [{"UploadHost": "up.fake.test", "Vid": "v-123", "SessionKey": "sk-1",
                                          "StoreInfos": [{"StoreUri": "tos/abc.mp3", "UploadID": "up-1", "Auth": "AUTH-1"}]}]}}})
        if u.netloc == "up.fake.test" and q.get("phase") == ["transfer"]:
            if self.fail_transfer:
                self.fail_transfer -= 1
                return self.reply(req, 503, {"error": "busy"})
            self.got["bytes"] = len(body)
            self.got["crc"] = "%08x" % (zlib.crc32(body) & 0xFFFFFFFF)
            assert h.get("x-upload-content-crc32") == self.got["crc"], (h.get("x-upload-content-crc32"), self.got["crc"])
            return self.reply(req, 200, {"code": 2000})
        if u.netloc == "up.fake.test" and q.get("phase") == ["finish"]:
            return self.reply(req, 200, {"code": 2000})
        if u.netloc == "vod.fake.test" and q.get("Action") == ["CommitUploadInner"]:
            return self.reply(req, 200, {"Result": {"Results": [{"Vid": "v-123", "VideoMeta": {"Duration": 12.5, "Md5": "md5-fake", "Format": "mp3", "Size": self.got.get("bytes", 0)}}]}})
        if u.path == "/lv/v1/common_task/new":
            j = json.loads(body.decode("utf-8"))
            cap = json.loads(j["tasks"][0]["payload"])["cap_json"]
            assert j["tasks"][0]["req_key"] == "cc_audio_subtitle_asr" and cap["audio"] == "v-123" and cap["language"] == self.lang, (cap, self.lang)
            if self.mode == "reject_403":
                return self.reply(req, 403, {"ret": "1003", "errmsg": "forbidden: version too low"})
            if self.mode == "ret_error":
                return self.reply(req, 200, {"ret": "2007", "errmsg": "device not allowed", "data": None})
            return self.reply(req, 200, {"ret": "0", "data": {"tasks": [{"id": "task-1", "token": "tok-1", "bind_id": ""}]}})
        if u.path == "/lv/v1/common_task/query":
            self.poll += 1
            if self.mode == "task_failed":
                return self.reply(req, 200, {"ret": "0", "data": {"tasks": [{"id": "task-1", "status": "failed", "payload": "{}"}]}})
            if self.poll < 3:
                return self.reply(req, 200, {"ret": "0", "data": {"tasks": [{"id": "task-1", "status": "running"}]}})
            utt = [{"text": "你好，欢迎收看", "start_time": 0, "end_time": 2400}, {"text": "  ", "start_time": 2400, "end_time": 2600}, {"text": "今天我们聊聊剪辑", "start_time": 2600, "end_time": 5200}]
            payload = {"utterances": utt} if self.mode != "nested" else {"result": {"data": {"utterances": utt}}}
            return self.reply(req, 200, {"ret": "0", "data": {"tasks": [{"id": "task-1", "status": "success", "payload": json.dumps(payload)}]}})
        return self.reply(req, 404, {"error": "no route " + req.url})


class CapCutFlow(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="cc-")
        self.audio = os.path.join(self.d, "a.mp3")
        with open(self.audio, "wb") as f:
            f.write(os.urandom(300 * 1024))         # > 64 KB: di qua nhanh gui tung manh

    def run_flow(self, mode, lang="vi-VN"):
        ad = FakeCapCut(mode)
        ad.lang = lang
        s = requests.Session()
        s.mount("https://", ad)
        cc = A.CapCut(language=lang, device=A.load_device() or None, session=s, debug_dir=self.d)
        return cc, ad

    def test_success_and_chunked_upload(self):
        cc, ad = self.run_flow("ok")
        got = cc.transcribe(self.audio, timeout=30)
        self.assertEqual([g["text"] for g in got], ["你好，欢迎收看", "今天我们聊聊剪辑"])
        self.assertEqual((got[0]["start_ms"], got[0]["end_ms"]), (0.0, 2400.0))
        self.assertEqual(ad.got["bytes"], 300 * 1024)
        self.assertGreaterEqual(ad.poll, 3)

    def test_nested_payload(self):
        cc, ad = self.run_flow("nested")
        self.assertEqual(len(cc.transcribe(self.audio, timeout=30)), 2)

    def test_retry_5xx_on_upload(self):
        cc, ad = self.run_flow("flaky_upload")
        self.assertEqual(len(cc.transcribe(self.audio, timeout=30)), 2)
        self.assertEqual(sum(1 for c in ad.calls if c[2].startswith("/upload/v1") and c[0] == "POST"), 3)   # 1 lan 503 + 1 lan duoc + finish

    def test_http_403_reports_server_text_and_writes_debug(self):
        cc, ad = self.run_flow("reject_403")
        with self.assertRaises(Fatal) as e:
            cc.transcribe(self.audio, timeout=30)
        msg = str(e.exception)
        self.assertIn("CapCut báo lỗi", msg)
        self.assertIn("version too low", msg)
        dbg = os.path.join(self.d, "capcut_asr_debug.txt")
        self.assertTrue(os.path.isfile(dbg), msg)
        with open(dbg, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("common_task/new", text)
        for secret in ("SECRETFAKE12345", "SESSIONTOKENFAKE9876", "AUTH-1", "tok-1"):
            self.assertNotIn(secret, text)

    def test_ret_error_code(self):
        cc, ad = self.run_flow("ret_error")
        with self.assertRaises(Fatal) as e:
            cc.transcribe(self.audio, timeout=30)
        self.assertIn("2007", str(e.exception))
        self.assertIn("device not allowed", str(e.exception))

    def test_task_failed(self):
        cc, ad = self.run_flow("task_failed")
        with self.assertRaises(Fatal) as e:
            cc.transcribe(self.audio, timeout=30)
        self.assertIn("thất bại", str(e.exception))

    def test_cancel(self):
        cc, ad = self.run_flow("ok")
        cc.cancel = lambda: True
        with self.assertRaises(Cancelled):
            cc.transcribe(self.audio, timeout=30)

    def test_redact(self):
        self.assertNotIn("abcdefgh12345", A.cc_redact('{"session_token": "abcdefgh12345"} x-amz-security-token=abcdefgh12345'))


if __name__ == "__main__":
    unittest.main()
