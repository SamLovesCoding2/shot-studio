#!/usr/bin/env python3
"""Greybox previs of a shot's real layout with one camera move: assets/previs/<shot>_<move>_v<N>.mp4
Layout (arena, audience-side camera): mascot block at centre mark, three dragon blocks on podiums behind, judges' table in the foreground,
stone arch right. Usage: camera_previs.py C6 push_in|arc|pull_back|lateral_track [--seconds 6] [--version 1]"""
import argparse, math, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from harness.media import ffmpeg
W, H, FPS = 1280, 720, 24
BOXES = [  # (x0,y0,z0, x1,y1,z1, grey) ; y up, z away from the audience-side camera
 (-0.35, 0, -0.2, 0.35, 1.5, 0.3, 215), (-3.0, 0, 3.0, -2.0, 1.4, 4.0, 150), (-0.6, 0, 3.4, 0.6, 2.2, 4.6, 120), (2.0, 0, 3.0, 3.0, 0.9, 4.0, 170),
 (-3.2, 0, -3.0, 3.2, 0.9, -2.2, 90), (4.2, 0, 1.0, 5.6, 3.4, 1.8, 140)]
FACES = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 3, 7, 4), (1, 2, 6, 5)]


def cam_pose(move, u):
    """camera position and look-at target for u in [0,1]; target is the mascot's face."""
    tgt = np.array([0.0, 1.2, 0.0]); e = u * u * (3 - 2 * u)
    if move == 'push_in': pos = np.array([0.0, 1.5, -6.5 + 5.2 * e])
    elif move == 'pull_back': pos = np.array([0.0, 1.5, -1.3 - 5.2 * e])
    elif move == 'arc':
        a = math.radians(-35 + 70 * e); r = 4.2; pos = np.array([r * math.sin(a), 1.6, -r * math.cos(a)])
    elif move == 'lateral_track': pos = np.array([-3.0 + 6.0 * e, 1.5, -5.0]); tgt = np.array([pos[0] * 0.3, 1.2, 0.0])
    else: raise SystemExit(f'unknown move {move}')
    return pos, tgt


def project(pts, pos, tgt, f=900.0):
    fwd = tgt - pos; fwd /= np.linalg.norm(fwd); right = np.cross([0, 1, 0], fwd); right /= np.linalg.norm(right); up = np.cross(fwd, right)
    rel = pts - pos; x, y, z = rel @ right, rel @ up, rel @ fwd
    z = np.maximum(z, 0.05); return np.stack([W / 2 + f * x / z, H / 2 - f * y / z], 1), z


def render(move, u):
    im = Image.new('RGB', (W, H), (24, 24, 26)); d = ImageDraw.Draw(im); pos, tgt = cam_pose(move, u)
    for g in np.arange(-8, 8.1, 1.0):  # floor grid
        for a, b in (((g, 0, -8), (g, 0, 8)), ((-8, 0, g), (8, 0, g))):
            p, z = project(np.array([a, b], float), pos, tgt)
            if (z > 0.3).all(): d.line([tuple(p[0]), tuple(p[1])], fill=(60, 60, 64), width=1)
    polys = []
    for x0, y0, z0, x1, y1, z1, gr in BOXES:
        v = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0], [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], float)
        p, z = project(v, pos, tgt)
        for k, fc in enumerate(FACES):
            polys.append((float(z[list(fc)].mean()), [tuple(p[i]) for i in fc], int(gr * (0.6 + 0.07 * k))))
    for _, poly, gr in sorted(polys, key=lambda t: -t[0]): d.polygon(poly, fill=(gr, gr, gr), outline=(20, 20, 20))
    return im


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('shot'); ap.add_argument('move'); ap.add_argument('--seconds', type=float, default=6.0); ap.add_argument('--version', type=int, default=1)
    a = ap.parse_args(); n = int(a.seconds * FPS); out = ROOT / 'assets/previs' / f'{a.shot}_{a.move}_v{a.version}.mp4'
    with tempfile.TemporaryDirectory() as d:
        for i in range(n): render(a.move, i / (n - 1)).save(f'{d}/f{i:04d}.png')
        subprocess.run([ffmpeg(), '-v', 'error', '-y', '-framerate', str(FPS), '-i', f'{d}/f%04d.png', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', str(out)], check=True)
    print(out)


if __name__ == '__main__': main()
