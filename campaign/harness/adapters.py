"""Model adapters: turn a neutral VideoRequest into a provider body and normalise the answers.

Normalised task status is one of: queued, running, succeeded, failed.
Adapters never retry a submit (a timed-out submit may still bill).

Built in:
  seedance  ModelArk content-generation tasks (the shipped, exercised path)
  generic   Any async HTTP model, described by a JSON config (see GenericAdapter)

Capability presets for other models live in PRESETS. They are starting points from
public docs (see docs/MODEL_RESEARCH.md) and must be checked against your account.
"""
import json
import re
from pathlib import Path

from . import providers
from .video_models import Capabilities

STATUS = {
    "queued": "queued", "pending": "queued", "submitted": "queued", "throttled": "queued", "dreaming": "queued",
    "running": "running", "processing": "running", "in_progress": "running",
    "succeeded": "succeeded", "success": "succeeded", "completed": "succeeded", "done": "succeeded",
    "failed": "failed", "fail": "failed", "error": "failed", "cancelled": "failed", "canceled": "failed", "expired": "failed",
}


def norm_status(raw):
    return STATUS.get(str(raw).strip().lower(), "running")


PRESETS = {
    "seedance-2.0": Capabilities("seedance-2.0", min_seconds=4, max_seconds=15, aspect_ratios=("16:9", "9:16", "1:1", "4:3", "3:4", "21:9", "adaptive"),
                                 resolutions=("480p", "720p"), last_frame=True, max_reference_images=9, reference_video=True,
                                 native_audio=True, max_prompt_chars=3000, cost_unit="token"),
    "seedance-2.5": Capabilities("seedance-2.5", min_seconds=4, max_seconds=30, aspect_ratios=("16:9", "9:16", "1:1", "4:3", "3:4", "21:9", "adaptive"),
                                 resolutions=("480p", "720p", "1080p", "2160p"), last_frame=True, max_reference_images=30, reference_video=True,
                                 native_audio=True, max_prompt_chars=3000, cost_unit="token"),
    "kling": Capabilities("kling", min_seconds=3, max_seconds=20, aspect_ratios=("16:9", "9:16", "1:1"), resolutions=("720p",),
                          first_frame=True, last_frame=False, cost_unit="credit"),
    "runway": Capabilities("runway", durations=(5, 10), aspect_ratios=("16:9", "9:16", "1:1"), resolutions=("720p",),
                           first_frame=True, cost_unit="credit"),
    "luma-ray2": Capabilities("luma-ray2", durations=(5, 9), aspect_ratios=("16:9", "9:16", "1:1", "4:3", "3:4", "21:9"), resolutions=("540p", "720p", "1080p"),
                              first_frame=True, last_frame=True, seed=False, cost_unit="credit"),
    "minimax-hailuo": Capabilities("minimax-hailuo", durations=(6, 10), aspect_ratios=("16:9", "9:16", "1:1"), resolutions=("768p", "1080p"),
                                   first_frame=True, last_frame=True, seed=False, cost_unit="credit"),
    "wan-2.2-local": Capabilities("wan-2.2-local", min_seconds=3, max_seconds=5, aspect_ratios=("16:9", "9:16"), resolutions=("480p", "720p"),
                                  first_frame=True, last_frame=True, cost_unit="unknown"),
}


class Adapter:
    caps = None

    def build(self, req):
        raise NotImplementedError

    def submit(self, body):
        raise NotImplementedError

    def poll(self, task_id):
        """Return {'status': normalised, 'video_url': str|None, 'error': str|None, 'raw': dict}."""
        raise NotImplementedError

    def download(self, url, dest):
        return providers.download(url, dest)


class SeedanceAdapter(Adapter):
    def __init__(self, model="dreamina-seedance-2-5-260628", preset="seedance-2.5", client=None):
        self.model, self.caps, self.client = model, PRESETS[preset], client or providers.ModelArk()

    def build(self, req, draft=True):
        content = [{"type": "text", "text": req.prompt}]
        if req.first_frame:
            content.append({"type": "image_url", "image_url": {"url": providers.data_url(req.first_frame)}, "role": "first_frame"})
        if req.last_frame:
            content.append({"type": "image_url", "image_url": {"url": providers.data_url(req.last_frame)}, "role": "last_frame"})
        for path in req.reference_images:
            content.append({"type": "image_url", "image_url": {"url": providers.data_url(path)}, "role": "reference_image"})
        if req.reference_video:
            content.append({"type": "video_url", "video_url": {"url": req.reference_video}, "role": "reference_video"})
        body = {"model": self.model, "content": content, "ratio": req.aspect_ratio, "resolution": req.resolution,
                "duration": req.seconds, "generate_audio": req.audio}
        if draft:
            body["draft"] = True
        if req.seed is not None:
            body["seed"] = req.seed
        if req.reference_images or req.reference_video:
            body["omni_reference_task_type"] = "reference"
        return body

    def submit(self, body):
        return self.client.submit_video(body)["id"]

    def poll(self, task_id):
        r = self.client.get_task(task_id)
        err = r.get("error")
        return {"status": norm_status(r.get("status")), "video_url": (r.get("content") or {}).get("video_url"),
                "error": json.dumps(err)[:300] if err else None, "raw": r}


def _dig(obj, path):
    """Read 'a.b.0.c' style paths from nested JSON."""
    for part in path.split("."):
        if obj is None:
            return None
        obj = obj[int(part)] if isinstance(obj, list) and part.isdigit() and int(part) < len(obj) else (obj.get(part) if isinstance(obj, dict) else None)
    return obj


class GenericAdapter(Adapter):
    """Any async task API described by config. Example config:

    {"name": "mymodel", "capabilities": {"min_seconds": 5, "max_seconds": 10},
     "submit": {"url": "https://api.example.com/v1/videos", "headers": {"Authorization": "Bearer ${MYMODEL_KEY}"},
                "body": {"model": "m1", "prompt": "${prompt}", "duration": "${seconds}", "aspect_ratio": "${aspect_ratio}"},
                "task_id": "id"},
     "poll": {"url": "https://api.example.com/v1/videos/${task_id}", "headers": {...},
              "status": "status", "video_url": "output.0.url", "error": "error.message"}}

    ${NAME} in headers is read from the environment; ${field} in bodies and URLs comes from the request.
    Keys never appear in config files or logs. Body values that are exactly one ${field} keep their type.
    Image inputs are sent as data URLs under ${first_frame}, ${last_frame}.
    """

    def __init__(self, config, http=None):
        self.cfg = config
        self.caps = Capabilities(name=config["name"], **config.get("capabilities", {}))
        self.http = http or self._http

    @staticmethod
    def _http(method, url, headers, body=None, timeout=120):
        from urllib.request import Request, urlopen
        req = Request(url, method=method, headers={"Content-Type": "application/json", **headers},
                      data=json.dumps(body).encode() if body is not None else None)
        with urlopen(req, timeout=timeout, context=providers.TLS) as r:
            return json.load(r)

    @staticmethod
    def _fill(value, fields):
        if isinstance(value, str):
            m = re.fullmatch(r"\$\{(\w+)\}", value)
            if m and m.group(1) in fields:
                return fields[m.group(1)]
            return re.sub(r"\$\{(\w+)\}", lambda m: str(fields.get(m.group(1), m.group(0))), value)
        if isinstance(value, dict):
            return {k: GenericAdapter._fill(v, fields) for k, v in value.items() if GenericAdapter._fill(v, fields) is not None}
        if isinstance(value, list):
            return [GenericAdapter._fill(v, fields) for v in value]
        return value

    def _headers(self, section):
        import os
        out = {}
        for k, v in self.cfg[section].get("headers", {}).items():
            def env(m):
                val = os.getenv(m.group(1))
                if val is None:
                    raise providers.ProviderError(f"Set {m.group(1)} in the environment before a live request.")
                return val
            out[k] = re.sub(r"\$\{(\w+)\}", env, v)
        return out

    def build(self, req):
        fields = {"prompt": req.prompt, "seconds": req.seconds, "aspect_ratio": req.aspect_ratio, "resolution": req.resolution,
                  "seed": req.seed, "audio": req.audio, "negative": "; ".join(req.negative) or None,
                  "first_frame": providers.data_url(req.first_frame) if req.first_frame else None,
                  "last_frame": providers.data_url(req.last_frame) if req.last_frame else None,
                  "reference_images": [providers.data_url(p) for p in req.reference_images] or None,
                  "reference_video": req.reference_video}
        return self._fill(self.cfg["submit"]["body"], fields)

    def submit(self, body):
        s = self.cfg["submit"]
        reply = self.http("POST", s["url"], self._headers("submit"), body)
        self._check(reply)
        tid = _dig(reply, s["task_id"])
        if not tid:
            raise providers.ProviderError("Provider accepted the request but returned no task id; check its console before resubmitting.")
        return str(tid)

    def _check(self, reply):
        code = self.cfg.get("error_code")  # e.g. {"path": "base_resp.status_code", "ok": 0} for APIs that answer errors with HTTP 200
        if code and _dig(reply, code["path"]) not in (code["ok"], None):
            raise providers.ProviderError(f"Provider error {_dig(reply, code['path'])}: {_dig(reply, code.get('message', 'x')) or ''}"[:300])

    def poll(self, task_id):
        p = self.cfg["poll"]
        reply = self.http("GET", self._fill(p["url"], {"task_id": task_id}), self._headers("poll"))
        self._check(reply)
        return {"status": norm_status(_dig(reply, p["status"])), "video_url": _dig(reply, p["video_url"]),
                "error": _dig(reply, p["error"]) if p.get("error") else None, "raw": reply}


def load(spec):
    """'seedance' or 'seedance:<model-id>' or a path to a generic JSON config."""
    if spec.startswith("seedance"):
        return SeedanceAdapter(*(spec.split(":", 1)[1:] or []))
    path = Path(spec)
    if path.is_file():
        return GenericAdapter(json.loads(path.read_text()))
    raise ValueError(f"unknown model '{spec}': use 'seedance[:model-id]' or a path to a generic adapter JSON")
