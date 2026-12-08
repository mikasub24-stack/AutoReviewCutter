from unittest import TestCase
from unittest.mock import patch
import requests
from subvoice import asr_cloud as a

class StopOnRefusal(TestCase):
    def test_no_more_requests_after_refusal(self):
        for status in (403, 412, 429, 200):
            with self.subTest(status=status), patch.object(a, "_bc_ban", [None]), patch.object(a, "_bc_pace"):
                session = requests.Session()
                response = requests.Response()
                response.status_code = status
                response._content = b'{"code":-352,"message":"denied"}'
                with patch.object(session, "request", return_value=response) as send:
                    for _ in range(2):
                        with self.assertRaisesRegex(a.BiliBlocked, "Đã dừng gửi"):
                            a.Bilibili(session=session)._api("GET", "/test", "test")
                    self.assertEqual(send.call_count, 1)
                    self.assertEqual(send.call_args.kwargs["headers"]["User-Agent"], "AutoStudio")
