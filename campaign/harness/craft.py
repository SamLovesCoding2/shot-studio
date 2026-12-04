"""Fixes for weaknesses every video model shares. Pure functions plus small ffmpeg helpers.

Each one comes from a documented failure (see docs/research/creator_pain_points.md):
negation ignored, references misused, text and logos garbled, color drift between shots,
seams where clips join, and money spent on a shot the model could not do.
"""
import re
import subprocess
from pathlib import Path

from . import media

# --- negation -> positive phrasing (negative prompts are weak; describe what you want) ---
POSITIVE = [
    (r"^no (text|words|captions|subtitles|letters)$", "clean frame with no on-screen writing, only the scene itself"),
    (r"^no (music|bgm|score)$", "only natural sound and dialogue, silent of any musical score"),
    (r"^no (people|humans|crowd)$", "an empty, uninhabited setting"),
    (r"^no (logo|logos|watermark|watermarks)$", "plain surfaces with unbranded packaging"),
    (r"^no (blur|motion blur)$", "sharp, crisp detail throughout"),
    (r"^no (camera shake|shaky camera)$", "a steady, stabilised camera"),
    (r"^no (cuts?|scene changes?)$", "one continuous take"),
    (r"^no (glasses|hat|beard|jewelry|jewellery)$", r"a bare face and head with no \1"),
]


def positive(negative):
    """Rewrite one 'no X' constraint as what should be there instead."""
    n = negative.strip().rstrip(".").lower()
    for pat, repl in POSITIVE:
        if re.match(pat, n):
            return re.sub(pat, repl, n)
    m = re.match(r"^(?:no|without|don't show|do not show|avoid)\s+(.+)$", n)
    return f"a frame in which {m.group(1)} is absent" if m else negative.strip().rstrip(".")


def rewrite_negatives(negatives):
    return [positive(n) for n in negatives]


# --- reference rules (per model family) ---
def reference_warnings(model, refs):
    """`refs` is a list of dicts: {'id','role','multi_view': bool, 'has_caption': bool}. Returns plain-language warnings."""
    w = []
    fam = model.lower()
    if fam.startswith("seedance") and len(refs) > 5:
        w.append(f"{len(refs)} references: this model family works best with 4 to 5; extras dilute the important ones")
    roles = [r.get("role") for r in refs]
    for role in sorted({r for r in roles if r and roles.count(r) > 1}):
        w.append(f"role '{role}' is used {roles.count(role)} times; give each reference one clear job")
    for r in refs:
        if r.get("multi_view") and fam.startswith("seedance"):
            w.append(f"{r['id']}: multi-view sheets cause duplicate characters on this model; use one headshot plus one full-body image")
        if r.get("has_caption"):
            w.append(f"{r['id']}: captions burned into a reference can be copied into the video; use a clean image")
    return w


# --- color consistency ---
def palette_line(kelvin=None, palette=(), contrast=None):
    bits = []
    if kelvin:
        bits.append(f"color temperature {int(kelvin)}K")
    if palette:
        bits.append("palette of " + ", ".join(palette))
    if contrast:
        bits.append(f"{contrast} contrast")
    return ("Consistent look across every shot: " + "; ".join(bits) + ".") if bits else ""


# --- cost ---
def estimate_cost(unit, seconds, price=None, tokens_per_second=None, tokens_price=None):
    """Return (amount, text). `unit` comes from the model's capabilities. Prices are the user's own numbers."""
    if price is not None:   # a per-second price is the simplest thing to know, so it works for any model
        return seconds * price, f"about {seconds * price:.2f} (your per-second price x {seconds}s)"
    if unit == "token" and tokens_per_second and tokens_price is not None:
        t = tokens_per_second * seconds
        return t * tokens_price, f"about {t:,} tokens, {t * tokens_price:.2f} at your token price"
    return None, "cost unknown: add your price per second in the Brief to see an estimate before you submit"


# --- seams: trim dead frames at joins ---
def trim_args(fps, drop_tail=6, drop_head=1):
    """Seconds to cut from the end of the earlier clip and the start of the next (research: generators slow down at the end)."""
    return drop_tail / fps, drop_head / fps


def trim(video, out, start=0.0, end_cut=0.0):
    probe = subprocess.run([media.ffprobe(), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                           capture_output=True, text=True, timeout=60, check=True)
    dur = float(probe.stdout.strip()) - start - end_cut
    if dur <= 0:
        raise ValueError("trim would remove the whole clip")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([media.ffmpeg(), "-v", "error", "-y", "-ss", f"{start}", "-i", str(video), "-t", f"{dur}", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", str(out)], check=True, capture_output=True, timeout=600)
    return Path(out)


# --- real logo on top of the finished video ---
POS = {"top-left": "20:20", "top-right": "W-w-20:20", "bottom-left": "20:H-h-20", "bottom-right": "W-w-20:H-h-20", "center": "(W-w)/2:(H-h)/2"}


def logo_filter(position="bottom-right", width=240, start=None, end=None):
    if position not in POS:
        raise ValueError(f"position must be one of {', '.join(POS)}")
    if not 16 <= int(width) <= 4000:
        raise ValueError("logo width must be 16 to 4000 pixels")
    enable = f":enable='between(t,{float(start)},{float(end)})'" if start is not None and end is not None else ""
    return f"[1:v]scale={int(width)}:-1[lg];[0:v][lg]overlay={POS[position]}{enable}"


def overlay_logo(video, logo, out, position="bottom-right", width=240, start=None, end=None):
    """Composite the brand's real logo file onto the video so the model never has to spell it."""
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cmd = [media.ffmpeg(), "-v", "error", "-y", "-i", str(video), "-i", str(logo), "-filter_complex",
           logo_filter(position, width, start, end), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "copy", str(out)]
    subprocess.run(cmd, check=True, capture_output=True, timeout=900)
    return Path(out)
