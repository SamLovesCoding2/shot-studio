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
import socket
from pathlib import Path

from . import providers
from .video_models import Capabilities

# HTTP codes that mean the vendor definitely did not take the job. 408/409/425/429/5xx stay "uncertain".
REJECTED_CODES = {400, 401, 403, 404, 413, 415, 422}

STATUS = {
    "queued": "queued", "pending": "queued", "submitted": "queued", "throttled": "queued", "dreaming": "queued",
    "running": "running", "processing": "running", "in_progress": "running",
    "succeeded": "succeeded", "succeed": "succeeded", "success": "succeeded", "completed": "succeeded", "done": "succeeded",
    "failed": "failed", "fail": "failed", "error": "failed", "cancelled": "failed", "blocked": "failed", "rejected": "failed", "moderated": "failed", "canceled": "failed", "expired": "failed",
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


def _jwt(access_env, secret_env):
    """Short-lived HS256 token, for APIs (Kling) that sign each request from an access key and secret."""
    import base64, hmac, hashlib, os, time

    def part(o):
        return base64.urlsafe_b64encode(json.dumps(o, separators=(",", ":")).encode()).rstrip(b"=")
    ak, sk = os.getenv(access_env), os.getenv(secret_env)
    if not ak or not sk:
        raise providers.ProviderError(f"Set {access_env} and {secret_env} in the environment before a live request.")
    now = int(time.time())
    msg = part({"alg": "HS256", "typ": "JWT"}) + b"." + part({"iss": ak, "exp": now + 1800, "nbf": now - 5})
    sig = base64.urlsafe_b64encode(hmac.new(sk.encode(), msg, hashlib.sha256).digest()).rstrip(b"=")
    return (msg + b"." + sig).decode()


def pixel_size(aspect, resolution):
    """('16:9','720p') -> (1280, 720); portrait keeps the short side: ('9:16','720p') -> (720, 1280)."""
    try:
        short = int(str(resolution).rstrip("p"))
        w, h = (float(x) for x in aspect.split(":"))
    except (AttributeError, ValueError):
        return None, None
    a = w / h
    return (round(short * a / 2) * 2, short) if a >= 1 else (short, round(short / a / 2) * 2)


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
        t = config.get("timeout", 120)
        self.http = http or (lambda m, u, h, b=None: self._http(m, u, h, b, timeout=t))

    @staticmethod
    def _http(method, url, headers, body=None, timeout=120):  # timeout is overridden by cfg['timeout'] in __init__
        from urllib.error import HTTPError, URLError
        from urllib.request import Request, urlopen
        req = Request(url, method=method, headers={"Content-Type": "application/json", **headers},
                      data=json.dumps(body).encode() if body is not None else None)
        secrets = [v.split()[-1] for v in headers.values() if len(v.split()[-1]) > 6]
        try:
            with urlopen(req, timeout=timeout, context=providers.TLS) as r:
                return json.load(r)
        except HTTPError as exc:
            try:
                text = exc.read().decode("utf-8", "replace")[:300]
            except Exception:
                text = ""
            for s in secrets:
                text = text.replace(s, "[REDACTED]")
            # 4xx (except a gateway timeout style 408) means the work was not accepted: safe to fix and resubmit.
            raise providers.ProviderError(f"HTTP {exc.code} from the model API: {text}", rejected=exc.code in REJECTED_CODES)
        except (URLError, TimeoutError, OSError) as exc:
            why = getattr(exc, "reason", exc)
            if isinstance(why, (ConnectionRefusedError, socket.gaierror)):  # never connected: nothing was sent
                raise providers.ProviderError("Could not connect to the model API; nothing was sent.", rejected=True)
            raise providers.ProviderError(f"Could not reach the model API ({type(exc).__name__}). It may or may not have received the request.")

    @staticmethod
    def _fill(value, fields):
        if isinstance(value, str):
            m = re.fullmatch(r"\$\{(\w+)(\|str)?\}", value)
            if m and m.group(1) in fields:
                v = fields[m.group(1)]
                return str(v) if m.group(2) and v is not None else v  # ${name|str} forces a string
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
            if v.startswith("${JWT:"):
                out[k] = "Bearer " + _jwt(*re.fullmatch(r"\$\{JWT:(\w+):(\w+)\}", v).groups())
                continue

            def env(m):
                val = os.getenv(m.group(1))
                if val is None:
                    raise providers.ProviderError(f"Set {m.group(1)} in the environment before a live request.")
                return val
            out[k] = re.sub(r"\$\{(\w+)\}", env, v)
        return out

    def build(self, req):
        pw, ph = pixel_size(req.aspect_ratio, req.resolution)
        fields = {"width": pw, "height": ph, "prompt": req.prompt, "seconds": req.seconds, "aspect_ratio": req.aspect_ratio, "resolution": req.resolution,
                  "seed": req.seed, "audio": req.audio, "negative": "; ".join(req.negative) or None,
                  "first_frame": providers.data_url(req.first_frame) if req.first_frame else None,
                  "last_frame": providers.data_url(req.last_frame) if req.last_frame else None,
                  "reference_images": [providers.data_url(p) for p in req.reference_images] or None,
                  "reference_video": req.reference_video}
        return self._fill(self.cfg["submit"]["body"], fields)

    def submit(self, body):
        s = self.cfg["submit"]
        reply = self.http("POST", s["url"], self._headers("submit"), body)
        self._check(reply, submit=True)
        tid = _dig(reply, s["task_id"])
        if not tid:
            raise providers.ProviderError("Provider accepted the request but returned no task id; check its console before resubmitting.")
        return str(tid)

    def _check(self, reply, submit=False):
        code = self.cfg.get("error_code")  # e.g. {"path": "base_resp.status_code", "ok": 0} for APIs that answer errors with HTTP 200
        if code and _dig(reply, code["path"]) not in (code["ok"], None):
            raise providers.ProviderError(f"Provider error {_dig(reply, code['path'])}: {_dig(reply, code.get('message', 'x')) or ''}"[:300], rejected=submit)

    def poll(self, task_id):
        p = self.cfg["poll"]
        reply = self.http("GET", self._fill(p["url"], {"task_id": task_id}), self._headers("poll"))
        self._check(reply)
        status, url = norm_status(_dig(reply, p["status"])), _dig(reply, p["video_url"])
        r = p.get("resolve")  # some APIs (MiniMax) return a file id; a second call turns it into a download URL
        if status == "succeeded" and not url and r and _dig(reply, r["id"]):
            url = _dig(self.http("GET", self._fill(r["url"], {"id": _dig(reply, r["id"])}), self._headers("poll")), r["video_url"])
        return {"status": status, "video_url": url,
                "error": _dig(reply, p["error"]) if p.get("error") else None, "raw": reply}


def load(spec):
    """'seedance' or 'seedance:<model-id>' or a path to a generic JSON config."""
    if spec.startswith("seedance"):
        return SeedanceAdapter(*(spec.split(":", 1)[1:] or []))
    path = Path(spec)
    if path.is_file():
        return GenericAdapter(json.loads(path.read_text()))
    raise ValueError(f"unknown model '{spec}': use 'seedance[:model-id]' or a path to a generic adapter JSON")
