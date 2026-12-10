import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from autoplay.source_lock import SourceLock


class SourceLockTest(unittest.TestCase):
    def test_replacement_leaves_old_handle_on_failure(self):
        guard = SourceLock()
        with patch("autoplay.source_lock._open_source", side_effect=[10, OSError("busy"), 20]) as op, \
             patch("autoplay.source_lock._close_source") as close:
            guard.replace("first.mp4")
            guard.replace("first.mp4")
            self.assertEqual(op.call_count, 1)
            with self.assertRaises(OSError):
                guard.replace("busy.mp4")
            self.assertEqual(guard._handle, 10)
            guard.replace("second.mp4")
            close.assert_called_with(10)
            self.assertEqual(guard._handle, 20)
            guard.close()
            close.assert_called_with(20)
            self.assertFalse(guard.protected)

    @unittest.skipUnless(os.name == "nt", "native sharing modes require Windows")
    def test_windows_real_delete_and_rename_blocked_then_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "nguồn.mp4", Path(tmp) / "đổi-tên.mp4"
            a.write_bytes(b"video")
            guard = SourceLock()
            try:
                guard.replace(a)
                self.assertTrue(guard.protected)
                self.assertEqual(a.read_bytes(), b"video")
                with self.assertRaises(PermissionError):
                    a.rename(b)
                with self.assertRaises(PermissionError):
                    a.unlink()
                self.assertTrue(a.is_file())
            finally:
                guard.close()
            a.rename(b)
            b.unlink()
            self.assertFalse(b.exists())

    @unittest.skipUnless(os.name == "nt" and shutil.which("ffmpeg"), "native FFmpeg test")
    def test_windows_ffmpeg_can_read_locked_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "nguồn.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=c=blue:s=64x64:r=5",
                            "-t","1","-pix_fmt","yuv420p",str(path)], check=True,timeout=20)
            guard = SourceLock()
            try:
                guard.replace(path)
                subprocess.run(["ffmpeg","-v","error","-i",str(path),"-f","null","-"],check=True,timeout=20)
            finally:
                guard.close()


if __name__ == "__main__":
    unittest.main()
