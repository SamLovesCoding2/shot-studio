"""Locate ffmpeg/ffprobe builds that include libx264.

Some machines have an older ffmpeg first on PATH (for example Anaconda's,
without libx264). Set STUDIO_FFMPEG / STUDIO_FFPROBE to override.
"""

import os
import shutil
import subprocess
from functools import lru_cache

CANDIDATES = ["/opt/homebrew/bin/{}", "/usr/local/bin/{}", "/usr/bin/{}"]


def _has_x264(ffmpeg):
    try:
        out = subprocess.run([ffmpeg, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=20).stdout
        return "libx264" in out
    except (OSError, subprocess.TimeoutExpired):
        return False


@lru_cache(maxsize=None)
def ffmpeg():
    if os.getenv("STUDIO_FFMPEG"):
        return os.environ["STUDIO_FFMPEG"]
    options = [c.format("ffmpeg") for c in CANDIDATES] + [shutil.which("ffmpeg") or ""]
    for path in options:
        if path and os.path.exists(path) and _has_x264(path):
            return path
    raise RuntimeError("No ffmpeg with libx264 found. Install one (brew install ffmpeg) or set STUDIO_FFMPEG.")


@lru_cache(maxsize=None)
def ffprobe():
    if os.getenv("STUDIO_FFPROBE"):
        return os.environ["STUDIO_FFPROBE"]
    sibling = os.path.join(os.path.dirname(ffmpeg()), "ffprobe")
    return sibling if os.path.exists(sibling) else (shutil.which("ffprobe") or "ffprobe")


def last_frame(video, dest):
    """Save the final frame of `video` as a PNG so the next shot can start from it (continuity chaining)."""
    import subprocess
    from pathlib import Path
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg(), "-v", "error", "-y", "-sseof", "-0.2", "-i", str(video), "-update", "1", "-frames:v", "1", str(dest)]
    subprocess.run(cmd, check=True, capture_output=True, timeout=120)
    if not dest.is_file() or dest.stat().st_size == 0:
        raise RuntimeError("could not extract the last frame")
    return dest
