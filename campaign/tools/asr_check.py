#!/usr/bin/env python3
"""Word-level transcript of a media file (faster-whisper small.en). Usage: asr_check.py file [file...]
Run with the venv python: /tmp/asr-venv/bin/python campaign/tools/asr_check.py ..."""
import sys, subprocess
import numpy as np
sys.path.insert(0, __import__('os').path.join(__import__('os').path.dirname(__file__), '..'))
from harness.media import ffmpeg
def load(f):
    raw = subprocess.run([ffmpeg(), '-v', 'error', '-i', f, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32)
from faster_whisper import WhisperModel
m = WhisperModel('small.en', device='cpu', compute_type='int8')
for f in sys.argv[1:]:
    segs, _ = m.transcribe(load(f), word_timestamps=True, vad_filter=False, condition_on_previous_text=False)
    print('==', f)
    for s in segs:
        print(f'  {s.start:5.1f}-{s.end:5.1f}  ' + ' '.join(f'{w.word.strip()}@{w.start:.1f}' for w in s.words))
