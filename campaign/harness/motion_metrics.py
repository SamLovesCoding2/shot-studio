"""Global camera-motion estimate from a video, numpy + PIL only (no OpenCV).
For consecutive sampled frames: best zoom factor (scale search, normalised correlation on the centre crop) and
horizontal / vertical shift (phase correlation after zoom compensation). Summaries: total zoom, total pan, direction."""
import subprocess
import numpy as np
from PIL import Image
from .media import ffmpeg

GW, GH, SAMPLE_FPS = 192, 108, 8


def frames(path, start=0.0, seconds=None):
    cmd = [ffmpeg(), '-v', 'error', '-ss', str(start)] + (['-t', str(seconds)] if seconds else []) + ['-i', str(path), '-vf', f'fps={SAMPLE_FPS},scale={GW}:{GH},format=gray', '-f', 'rawvideo', '-']
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, GH, GW).astype(np.float32)


def _ncc(a, b):
    a = a - a.mean(); b = b - b.mean(); d = np.sqrt((a * a).sum() * (b * b).sum()) + 1e-6
    return float((a * b).sum() / d)


def _scale(img, s):
    im = Image.fromarray(img.astype(np.uint8)); cx, cy = GW / 2, GH / 2
    # output pixel (x,y) samples input at centre + (p-centre)/s
    return np.asarray(im.transform((GW, GH), Image.AFFINE, (1 / s, 0, cx - cx / s, 0, 1 / s, cy - cy / s), resample=Image.BILINEAR), np.float32)


def _shift(a, b):
    A, B = np.fft.fft2(a - a.mean()), np.fft.fft2(b - b.mean()); R = A * np.conj(B); R /= np.abs(R) + 1e-6
    r = np.fft.ifft2(R).real; y, x = np.unravel_index(r.argmax(), r.shape)
    return (x if x < GW // 2 else x - GW), (y if y < GH // 2 else y - GH)


def estimate(path, start=0.0, seconds=None):
    F = frames(path, start, seconds); scales = np.linspace(0.93, 1.08, 31); zs, dxs, dys = [], [], []
    m = (slice(GH // 6, -GH // 6), slice(GW // 6, -GW // 6))
    for a, b in zip(F[:-1], F[1:]):
        sc = [_ncc(_scale(a, s)[m], b[m]) for s in scales]; s = float(scales[int(np.argmax(sc))])
        dx, dy = _shift(_scale(a, s), b); zs.append(s); dxs.append(-dx); dys.append(-dy)
    zs, dxs, dys = np.array(zs), np.array(dxs, float), np.array(dys, float)
    zoom_total = float(np.prod(zs)); pan = float(dxs.sum()); tilt = float(dys.sum())
    cons = float(abs(np.sign(dxs[np.abs(dxs) > 0.5]).mean())) if (np.abs(dxs) > 0.5).any() else 0.0
    return dict(frames=len(F), zoom_total=round(zoom_total, 3), pan_px_total=round(pan, 1), tilt_px_total=round(tilt, 1),
                zoom_steady=round(float((zs > 1.003).mean()), 2), pan_sign_consistency=round(cons, 2), label=label(zoom_total, pan, GW, cons))


def label(zoom, pan, w, consistency=None):
    """thresholds calibrated on the greybox previs (push_in: zoom 2.69, pan 0; arc: zoom 1.44, pan 18% of width, sign-consistent)."""
    lateral = abs(pan) >= 0.12 * w and (consistency is None or consistency >= 0.8)
    if lateral and zoom < 2.0: return 'arc_or_lateral'
    if zoom >= 1.12: return 'push_in'
    if zoom <= 0.9: return 'pull_back'
    return 'static_or_weak'
