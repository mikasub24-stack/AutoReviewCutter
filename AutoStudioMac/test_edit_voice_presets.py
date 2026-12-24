import hashlib
import math
import shutil
import struct
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path

from PIL import Image
import edit_render as R


def read_wave(path):
    with wave.open(str(path),"rb") as f:
        n=f.getnframes()
        return n,f.getframerate(),f.readframes(n)


def signal_extent(pcm):
    # First sample exceeding modest audibility; count stereo samples as one frame.
    return next(i//2 for i,v in enumerate(struct.iter_unpack("<h",pcm)) if abs(v[0])>200)


class TestVoicePresets(unittest.TestCase):
    def test_preview_and_export_share_voice_chain(self):
        ff=shutil.which("ffmpeg")
        self.assertTrue(ff, "FFmpeg is required")
        with tempfile.TemporaryDirectory() as td:
            d=Path(td)
            clip_source=d/"voice.wav"
            with wave.open(str(clip_source),"wb") as w:
                w.setparams((1,2,48000,0,"NONE","not compressed"))
                # Two syllable-like bursts at known boundaries, with bass and consonant frequencies.
                buf=bytearray()
                for i in range(3*48000):
                    t=i/48000
                    amp=1 if .48<=t<.95 or 1.4<=t<1.78 else 0
                    v=amp*sum(a*math.sin(2*math.pi*f*t) for a,f in [(2400,170),(2400,280),(1800,2800),(1000,7200)])
                    buf+=struct.pack("<h",int(v))
                w.writeframes(buf)
            source_hash=hashlib.sha256(clip_source.read_bytes()).hexdigest()
            still=d/"still.png"
            Image.new("RGB",(256,144),(26,40,62)).save(still)
            R.SIZES["256 × 144"]=(256,144)
            rec=dict(path=str(clip_source),start=.61,end=3.61,gain=1,speed=1.,pitch=False)
            p=dict(size="256 × 144",fps=24,clips=[dict(path=str(still),out=4.,audio=False,**{"in":0.})],
                   layers=[],audio=[rec])
            out_hashes=set()
            starts=[]
            export_starts=[]
            for i,preset in enumerate(R.VOICE_CHOICES):
                rec["voice_fx"]=preset
                out=d/("sample%d.wav"%i)
                R.voice_sample(ff,rec,out,at=rec["start"],seconds=2.3)
                n,hz,pcm=read_wave(out)
                self.assertEqual(hz,48000)
                self.assertEqual(n,110400)
                out_hashes.add(hashlib.sha256(pcm).digest())
                starts.append(signal_extent(pcm))
                mp4=d/("output%d.mp4"%i)
                R.render(ff,p,mp4,auto=False)
                data=subprocess.check_output([ff,"-loglevel","error","-i",str(mp4),"-vn","-f","s16le","-c:a","pcm_s16le","-"])
                export_starts.append(signal_extent(data))
            self.assertEqual(len(out_hashes),len(R.VOICE_CHOICES))
            self.assertLess(max(starts)-min(starts),48)  # less than 1 ms
            self.assertLess(max(export_starts)-min(export_starts),192)  # less than 4 ms incl. AAC
            self.assertAlmostEqual(export_starts[0]/48000,.61+.48,delta=.025)
            self.assertTrue(R.voice_filters(dict(rec,voice_fx="arbitrary")).endswith("atempo=1.000000"))
            self.assertEqual(hashlib.sha256(clip_source.read_bytes()).hexdigest(),source_hash)

if __name__=="__main__":
    unittest.main()
