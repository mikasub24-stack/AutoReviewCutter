# -*- coding: utf-8 -*-
"""Thanh tiến trình khi tải / cài: đọc đúng dòng pip và dòng tải model (mẫu dòng lấy từ lần tải thật)."""
import unittest
from unittest import mock

from ninhdon import dlprogress as DL, engine as E, fastread as F


class Lines(unittest.TestCase):
    def test_pip_download_moves_the_bar(self):
        r = DL.Reader()
        self.assertEqual(r.feed("Downloading https://download-r2.pytorch.org/whl/cu128/torch-2.8.0%2Bcu128-cp312-cp312-win_amd64.whl (3461.4 MB)"), (True, None))
        self.assertEqual(r.feed("Progress 0 of 3461400000"), (False, (0, "Đang tải torch: 0% · 0 / 3461 MB")))
        self.assertEqual(r.feed("Progress 1730700000 of 3461400000"), (False, (50, "Đang tải torch: 50% · 1730 / 3461 MB")))
        self.assertEqual(r.feed("Progress 3461400000 of 3461400000")[1][0], 100)

    def test_install_phase_and_ordinary_lines(self):
        r = DL.Reader()
        keep, bar = r.feed("Installing collected packages: mpmath, sympy, torch")
        self.assertTrue(keep)
        self.assertIsNone(bar[0])
        self.assertIn("đang cài đặt", bar[1])
        self.assertEqual(r.feed("Requirement already satisfied: filelock"), (True, None))
        self.assertEqual(r.feed("Đọc thử bằng card…"), (True, (None, "Đọc thử bằng card")))

    def test_model_download_follows_bytes_while_file_line_stays_at_zero(self):
        r = DL.Reader()
        keep, bar = r.feed("update/model.safetensors: reconstructing file:   0%|          |  0.00B /  248MB            \x1b[A")
        self.assertEqual((keep, bar[0]), (False, 0))
        keep, bar = r.feed("update/model.safetensors: downloading bytes: ███     |  124MB, 10.7MB/s")
        self.assertEqual((keep, bar), (False, (50, "Đang tải model.safetensors: 50% · 124 / 248 MB")))
        self.assertEqual(r.feed("update/model.safetensors: downloading bytes: █████████|  260MB, 17.7MB/s")[1][0], 99)
        self.assertEqual(r.feed("update/model.safetensors: reconstructing file: 100%|██████████|  248MB /  248MB, 22.7MB/s")[1][0], 100)

    def test_plain_model_bar_and_small_files(self):
        r = DL.Reader()
        self.assertEqual(r.feed("model.safetensors:  45%|████▌     | 111M/248M [00:05<00:06, 22MB/s]")[1], (44, "Đang tải model.safetensors: 44% · 111 / 248 MB"))
        self.assertEqual(r.feed("voices.json:  100%|██████████| 12.0kB / 12.0kB"), (False, None))
        self.assertEqual(r.feed("Fetching 7 files:  14%|█▍        | 1/7 [00:00<00:02]"), (False, None))
        self.assertEqual(r.feed("x: downloading bytes: |  16.4kB"), (False, None))


class CardTest(unittest.TestCase):
    def test_model_download_lines_reach_the_bar_during_the_card_test(self):
        got = []
        take = F.progress_only(got.append)
        lines = ["update/model.safetensors:  45%|###  | 111M/248M", "update/model.safetensors: downloading bytes: |  20.8MB", "Loading model..."]
        for s in lines:
            take(s)
        self.assertEqual(got, lines[:2])


class PipArgs(unittest.TestCase):
    def run_with(self, codes):
        calls, it = [], iter(codes)

        def run(cmd, timeout=40, **kw):
            calls.append(cmd)
            return mock.Mock(returncode=next(it))
        with mock.patch.object(E, "_run", run):
            return E.pip_progress("py", lambda s: None), calls

    def test_new_pip_is_used_as_is(self):
        self.assertEqual(self.run_with([0])[0], ["--progress-bar", "raw"])

    def test_old_pip_is_updated_first(self):
        args, calls = self.run_with([1, 0, 0])
        self.assertEqual(args, ["--progress-bar", "raw"])
        self.assertEqual(calls[1][1:], ["-m", "pip", "install", "-U", "pip"])

    def test_old_pip_that_cannot_be_updated_keeps_working(self):
        self.assertEqual(self.run_with([1, 1, 1])[0], [])


if __name__ == "__main__":
    unittest.main()
