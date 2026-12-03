"""Provider-neutral video requests and per-model capability checks.

A shot is described once as a VideoRequest. Each model declares what it can
do (Capabilities). `plan()` compares the two and returns a list of problems
(blocking) and notes (the request was adjusted), so a shot never silently
loses a reference frame or gets a duration the model will reject.
"""
from dataclasses import dataclass, field, replace
from typing import Optional


@dataclass(frozen=True)
class Capabilities:
    name: str
    durations: tuple = ()          # allowed whole seconds; empty means min/max range
    min_seconds: int = 1
    max_seconds: int = 10
    aspect_ratios: tuple = ("16:9", "9:16", "1:1")
    resolutions: tuple = ("720p",)
    first_frame: bool = True
    last_frame: bool = False
    max_reference_images: int = 0
    reference_video: bool = False
    native_audio: bool = False
    seed: bool = True
    negative_prompt: bool = False  # separate field; otherwise fold into the prompt
    max_prompt_chars: int = 2000
    cost_unit: str = "unknown"     # "second" | "token" | "credit" | "unknown"


@dataclass(frozen=True)
class VideoRequest:
    prompt: str
    seconds: int = 5
    aspect_ratio: str = "16:9"
    resolution: str = "720p"
    first_frame: Optional[str] = None      # local path
    last_frame: Optional[str] = None
    reference_images: tuple = ()           # local paths
    reference_video: Optional[str] = None  # public https URL
    audio: bool = False
    seed: Optional[int] = None
    negative: tuple = ()


@dataclass
class Plan:
    request: VideoRequest
    problems: list = field(default_factory=list)   # blocking
    notes: list = field(default_factory=list)      # adjustments made

    @property
    def ok(self):
        return not self.problems


def nearest_duration(caps, seconds):
    if caps.durations:
        return min(caps.durations, key=lambda d: (abs(d - seconds), d))
    return max(caps.min_seconds, min(caps.max_seconds, seconds))


def plan(req, caps):
    """Check `req` against `caps`. Adjust only what is safe; report the rest."""
    p = Plan(req)
    r = req
    secs = nearest_duration(caps, r.seconds)
    if secs != r.seconds:
        if secs < r.seconds:
            p.problems.append(f"{caps.name} cannot make {r.seconds}s in one clip (max useful {secs}s); split the shot or chain clips")
        else:
            p.notes.append(f"duration {r.seconds}s raised to {secs}s (model minimum); trim in the edit")
            r = replace(r, seconds=secs)
    if r.aspect_ratio not in caps.aspect_ratios:
        p.problems.append(f"aspect ratio {r.aspect_ratio} not supported (use one of {', '.join(caps.aspect_ratios)})")
    if r.resolution not in caps.resolutions:
        p.problems.append(f"resolution {r.resolution} not supported (use one of {', '.join(caps.resolutions)})")
    if r.last_frame and not r.first_frame:
        p.problems.append("last_frame needs first_frame")
    if r.first_frame and not caps.first_frame:
        p.problems.append("this model has no first-frame input")
    if r.last_frame and not caps.last_frame:
        p.problems.append("this model cannot pin a last frame")
    if r.reference_images and (r.first_frame or r.last_frame) and caps.max_reference_images:
        p.notes.append("pinned frames and reference images are sent together; some models ignore one of them")
    if len(r.reference_images) > caps.max_reference_images:
        p.problems.append(f"{len(r.reference_images)} reference images but the model accepts {caps.max_reference_images}")
    if r.reference_video and not caps.reference_video:
        p.problems.append("this model has no reference-video input")
    if r.audio and not caps.native_audio:
        p.notes.append("native audio is unsupported; generate the sound separately")
        r = replace(r, audio=False)
    if r.seed is not None and not caps.seed:
        p.notes.append("seed is ignored by this model; takes will not be reproducible")
        r = replace(r, seed=None)
    prompt = r.prompt
    if r.negative and not caps.negative_prompt:
        prompt += " Avoid: " + "; ".join(r.negative) + "."
        p.notes.append("negative prompt folded into the prompt text; negation is unreliable, describe what you want instead")
        r = replace(r, negative=())
    if len(prompt) > caps.max_prompt_chars:
        p.problems.append(f"prompt is {len(prompt)} characters; limit is {caps.max_prompt_chars}")
    p.request = replace(r, prompt=prompt)
    return p


def split_seconds(total, caps):
    """Split a long shot into clip lengths the model can make. Uses the longest allowed clip first."""
    longest = max(caps.durations) if caps.durations else caps.max_seconds
    shortest = min(caps.durations) if caps.durations else caps.min_seconds
    parts, left = [], total
    while left > 0:
        n = min(longest, left)
        if n < shortest:
            if parts:
                parts[-1] = parts[-1]  # the extra tail is trimmed in the edit
            else:
                parts.append(shortest)
            break
        parts.append(nearest_duration(caps, n))
        left -= n
    return parts
