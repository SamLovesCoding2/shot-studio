#!/usr/bin/env python3
"""Find where speech actually is in an audio/video file (energy based, 20 ms windows), so cuts are never placed inside a word.
Usage: speech_spans.py file [threshold_db=-42] [merge_gap=0.25]   -> prints spans in seconds."""
import re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from harness.media import ffmpeg

def spans(path, thr=-42.0, gap=0.25, h=0.01):
    # use the real frame timestamps (pts_time); counting frames at a fixed step drifts and gave wrong cut points
    r = subprocess.run([ffmpeg(), '-nostats', '-i', str(path), '-af', f'pan=mono|c0=0.5*c0+0.5*c1,asetnsamples=n=480:p=1,astats=metadata=1:reset=1:length={h},ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-', '-f', 'null', '-'], capture_output=True, text=True)
    pts = [float(x) for x in re.findall(r'pts_time:([\d.]+)', r.stdout)]
    lv = [(-120.0 if x in ('-inf', 'inf') else float(x)) for x in re.findall(r'RMS_level=(-?[\d.]+|-inf)', r.stdout)]
    out, start, last = [], None, None
    for t, v in zip(pts, lv):
        if v > thr:
            if start is None: start = t
            elif t - last > gap: out.append((start, last + h)); start = t
            last = t
    if start is not None: out.append((start, last + h))
    return out

if __name__ == '__main__':
    thr = float(sys.argv[2]) if len(sys.argv) > 2 else -42; gap = float(sys.argv[3]) if len(sys.argv) > 3 else 0.25
    for a, b in spans(sys.argv[1], thr, gap): print(f'{a:.2f} - {b:.2f}  ({b-a:.2f}s)')
