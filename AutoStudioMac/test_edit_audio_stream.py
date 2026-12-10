"""Lock down samples, encoded packet order, duration and cancellation."""
import random
import shutil
import subprocess
import tempfile
import threading
import unittest
import wave
from pathlib import Path

from edit_parallel import _AudioPipe


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg/FFprobe required")
class AudioStreamTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.ff = shutil.which("ffmpeg")
        self.fp = shutil.which("ffprobe")
        self.gate = threading.Event()

    def ffmpeg(self, *args):
        return subprocess.check_output([self.ff, "-hide_banner", "-v", "error", "-y", *args],
                                       cwd=self.root, timeout=60)

    def pcm(self, k, n, channels=2):
        with wave.open(str(self.root/f"aud{k}.wav"), "wb") as w:
            w.setparams((channels,2,48000,0,"NONE","not compressed"))
            w.writeframes(random.Random(k).randbytes(n*channels*2))

    def test_pipe_matches_continuous_concat_even_if_pcm_finishes_out_of_order(self):
        sizes=[11383,187418,8193,237,38145]*3
        for k,n in enumerate(sizes):
            self.pcm(k,n)
        (self.root/"auds.txt").write_text("".join(f"file 'aud{k}.wav'\n" for k in range(len(sizes))),
                                          encoding="ascii")
        for kbps in (128,192,320):
            self.ffmpeg("-f","concat","-safe","0","-i","auds.txt","-c:a","aac","-b:a",f"{kbps}k","old.m4a")
            worker=_AudioPipe(self.ff,self.root,kbps,len(sizes),self.gate)
            try:
                for k in reversed(range(len(sizes))):
                    worker.ready.put(k)
                self.assertTrue(worker.finish(), str(worker.error))
                self.assertEqual(self.packets("old.m4a"),self.packets("audio.m4a"))
                self.assertEqual(self.info("old.m4a"),self.info("audio.m4a"))
                self.assertTrue(all((self.root/f"aud{k}.wav").is_file() for k in range(len(sizes))))
            finally:
                worker.abort()

    def packets(self,p):
        return self.ffmpeg("-i",p,"-map","0:a","-c:a","copy","-f","adts","pipe:1")

    def info(self,p):
        return subprocess.check_output([self.fp,"-v","error","-show_entries",
                                       "stream=start_pts,duration_ts,nb_frames","-of","json",p],
                                       cwd=self.root,timeout=10)

    def test_incompatible_input_leaves_original_wav_for_fallback(self):
        self.pcm(0,12000,channels=1)
        worker=_AudioPipe(self.ff,self.root,192,1,self.gate)
        try:
            worker.ready.put(0)
            self.assertFalse(worker.finish())
            self.assertIsInstance(worker.error,ValueError)
            self.assertTrue((self.root/"aud0.wav").exists())
            self.assertFalse((self.root/"audio.m4a").exists())
        finally:
            worker.abort()

    def test_cancel_kills_aac_even_while_waiting_for_pcm(self):
        worker=_AudioPipe(self.ff,self.root,192,20,self.gate)
        try:
            self.gate.set()
            self.assertFalse(worker.finish())
        finally:
            worker.abort()
        self.assertIsNotNone(worker.proc.poll())
        self.assertFalse(worker.thread.is_alive())
