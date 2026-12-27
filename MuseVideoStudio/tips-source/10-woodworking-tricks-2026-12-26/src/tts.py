"""Record every narration line with Chatterbox. Files are named by a hash of the text."""
import hashlib
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import soundfile as sf
import torch
from chatterbox.tts import ChatterboxTTS

from script import all_lines, extra_lines

out = sys.argv[1]


def path_for(text):
    return os.path.join(out, hashlib.sha1(text.encode()).hexdigest()[:12] + ".wav")


todo = [(k, t) for k, t in all_lines() + extra_lines() if not os.path.exists(path_for(t))]
print("lines to record:", len(todo), flush=True)
torch.set_num_threads(int(os.environ.get("TTS_THREADS", "3")))
model = ChatterboxTTS.from_pretrained(device="cpu")
for i, (k, text) in enumerate(todo):
    t = time.time()
    torch.manual_seed(int(hashlib.sha1(text.encode()).hexdigest()[:6], 16))
    wav = model.generate(text, exaggeration=0.55, cfg_weight=0.4, temperature=0.7)
    sf.write(path_for(text), wav.squeeze(0).numpy(), model.sr)
    print("REC", k, f"{wav.shape[-1] / model.sr:.2f}s audio in {time.time() - t:.1f}s", flush=True)
print("done")
