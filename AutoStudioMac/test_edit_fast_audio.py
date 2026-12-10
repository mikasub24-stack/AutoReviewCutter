import copy
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

import audio
import tools
import edit_render as R
import edit_premix as M


@unittest.skipUnless(audio.have_ffmpeg(),"FFmpeg required")
class FastAudioWindowTests(unittest.TestCase):
    def test_premix_is_identical_with_and_without_seeking(self):
        ff=tools.find_ffmpeg()
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            wav=root/"voice.wav"
            rng=np.random.default_rng(312)
            sr=M.SR
            xy=rng.integers(-32768,32767,(sr*75,2),dtype=np.int16)
            # Dense changing PCM, including peaks above the export limiter.
            with wave.open(str(wav),"wb") as w:
                w.setparams((2,2,sr,0,"NONE","not compressed"))
                w.writeframes(xy.astype("<i2").tobytes())
            src=root/"source.mp4"
            subprocess.run([ff,"-y","-v","error","-f","lavfi","-i","color=black:s=160x90:r=30",
               "-f","lavfi","-i","sine=f=280:sample_rate=44100","-t","75","-c:v","libx264","-c:a","aac",str(src)],check=True)
            base=dict(size="1920 × 1080",fps=30,layers=[dict(kind="text",text="Chữ",start=1,end=75)],
                clips=[dict(path=str(src),audio=True,**{"in":0.,"out":75.})],
                audio=[dict(path=str(wav),start=0.,end=75.,speed=1.,gain=1.)])
            for gain in (0.,.2):
                for k,span in enumerate(((0.,2.4),(34.4,36.381),(38.381,41.000023),(71.000023,74.95))):
                    def render(p, name):
                        out=root/name
                        cmd=R.build(ff,p,root,"cpu",out,{},part="audio",window=span,tag="_"+name)
                        subprocess.run(cmd,cwd=root,check=True,capture_output=True)
                        with wave.open(str(out),"rb") as w:
                            return w.getparams(),w.readframes(w.getnframes()),cmd
                    p=dict(base,source_gain=gain)
                    fast=copy.deepcopy(p);fast["audio"][0]["_export_pcm48"]=True
                    before=copy.deepcopy(fast)
                    old_params,old_pcm,_=render(p,"old.wav")
                    new_params,new_pcm,cmd=render(fast,"new.wav")
                    self.assertEqual(fast,before)
                    self.assertEqual(old_params,new_params,(gain,k))
                    self.assertEqual(old_pcm,new_pcm,(gain,k))
                    if k>0:self.assertGreater(cmd.count("-ss"), int(gain>0))
                    if not gain:self.assertNotIn(str(src),cmd)
                    else:self.assertIn(str(src),cmd)

    def test_parallel_pcm_then_one_aac_is_identical_to_serial_export(self):
        from unittest.mock import patch
        import edit_parallel as P
        ff=tools.find_ffmpeg()
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            src=root/"source.mp4"
            subprocess.run([ff,"-y","-v","error","-f","lavfi","-i","color=gray:s=160x90:r=24",
                "-f","lavfi","-i","sine=f=280:sample_rate=44100","-t","7","-c:v","libx264",
                "-c:a","aac",str(src)],check=True)
            voice=root/"voice.wav"
            t=np.arange(2*48000)/48000
            a=(14000*np.sin(2*np.pi*581*t)).astype("<i2")
            with wave.open(str(voice),"wb") as w:
                w.setparams((2,2,48000,0,"NONE","not compressed"))
                w.writeframes(np.repeat(a,2).astype("<i2").tobytes())
            p=dict(size="1920 × 1080",fps=24,source_gain=.2,
                clips=[dict(path=str(src),audio=True,**{"in":float(i),"out":float(i+1)}) for i in range(7)],
                audio=[dict(path=str(voice),start=t,end=t+1.5,gain=.8,speed=1.2,semitones=2.) for t in (.45,1.6,4.24)],
                layers=[dict(kind="text",text="Khớp tiếng",start=.45,end=1.95,size=.05,x=.5,y=.8)])
            before=copy.deepcopy(p)
            outputs=[]
            for parallel, stream in ((1,False),(5,False),(5,True)):
                folder=root/f"{parallel}-{stream}";folder.mkdir()
                out=folder/"render.mp4"
                with patch.object(P,"audio_job_limit",return_value=parallel), \
                     patch.object(P,"AUDIO_PIPE_MIN_WINDOWS",0 if stream else 999), \
                     patch.object(P.os,"cpu_count",return_value=16), \
                     patch.object(P,"_AudioPipe",wraps=P._AudioPipe) as pipe:
                    P.render(ff,p,folder,out,"cpu",{"res":"480p","fps":24},lambda _:None,None,
                        lambda *_:p,2,windows=[(float(i),float(i+1)) for i in range(7)])
                    self.assertEqual(pipe.call_count,int(stream))
                if stream:
                    self.assertFalse((folder/"auds.txt").exists(),"AAC streaming must actually finish")
                raw=subprocess.check_output([ff,"-v","error","-i",str(out),"-map","0:a","-c:a","copy","-f","adts","pipe:1"])
                self.assertGreater(len(raw),1000)
                outputs.append(raw)
            self.assertEqual(p,before)
            self.assertEqual(outputs[0],outputs[1])
            self.assertEqual(outputs[0],outputs[2])

    def test_default_limits_keep_five_jobs_for_audio_only_on_large_cpu(self):
        from edit_parallel import audio_job_limit
        self.assertEqual(audio_job_limit(16,False,"nvenc"),3)
        self.assertEqual(audio_job_limit(16,True,"nvenc"),5)
        self.assertEqual(audio_job_limit(16,False,"cpu"),1)
        self.assertEqual(audio_job_limit(4,True,"nvenc"),2)
