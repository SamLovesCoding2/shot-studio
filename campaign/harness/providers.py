"""Video-generation API client (ModelArk). The API key comes only from ARK_API_KEY or .env.

Submits are never retried automatically: a timed-out submit may still have
created a paid task, so the caller must check before resubmitting.
"""

import base64
import json
import mimetypes
import os
import ssl
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = "https://ark.ap-southeast.bytepluses.com/api/v3"
TASKS = BASE + "/contents/generations/tasks"
IMAGES = BASE + "/images/generations"
CHAT = BASE + "/chat/completions"
TLS = ssl.create_default_context(cafile="/etc/ssl/cert.pem" if Path("/etc/ssl/cert.pem").is_file() else None)


class ProviderError(RuntimeError):
    """rejected=True means the provider definitely did not accept the work (safe to fix and resubmit)."""
    def __init__(self, message="", rejected=False):
        super().__init__(message)
        self.rejected = rejected


def api_key():
    key = os.getenv("ARK_API_KEY")
    if not key:
        for env in (Path(__file__).resolve().parents[2] / ".env", Path(__file__).resolve().parents[1] / ".env"):
            if env.is_file():
                for line in env.read_text().splitlines():
                    if line.startswith("ARK_API_KEY="):
                        key = line.split("=", 1)[1].strip()
                        break
            if key:
                break
    if not key:
        raise ProviderError("Set ARK_API_KEY (environment or .env) before a live request.")
    return key


def call(url, body=None, timeout=120):
    key = api_key()
    req = Request(url, headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
                  data=json.dumps(body).encode() if body is not None else None)
    attempts = 3 if body is None else 1  # only idempotent GETs are retried
    for i in range(attempts):
        try:
            with urlopen(req, timeout=timeout, context=TLS) as r:
                return json.load(r)
        except HTTPError as exc:
            if exc.code in (429, 500, 502, 503, 504) and i + 1 < attempts:
                time.sleep(2 ** i)
                continue
            try:
                err = json.loads(exc.read()).get("error", {})
                msg = f"{err.get('code', '')}: {err.get('message', '')}"
            except Exception:
                msg = "see provider console"
            raise ProviderError(f"ModelArk HTTP {exc.code} {msg}".replace(key, "[REDACTED]"), rejected=exc.code == 400)
        except (URLError, TimeoutError) as exc:
            if i + 1 < attempts:
                time.sleep(2 ** i)
                continue
            raise ProviderError(f"ModelArk connection failed ({exc}). If this was a submit, check the console before resubmitting.")


def download(url, dest, timeout=180):
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urlopen(url, timeout=timeout, context=TLS) as r, tmp.open("wb") as out:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            out.write(chunk)
    tmp.replace(dest)
    return dest


def data_url(path):
    path = Path(path)
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    return "data:" + mime + ";base64," + base64.b64encode(path.read_bytes()).decode()


class ModelArk:
    """Thin wrapper; tests replace it with a fake that records calls."""

    def generate_image(self, body):
        return call(IMAGES, body, timeout=600)

    def submit_video(self, body):
        return call(TASKS, body)

    def get_task(self, task_id):
        return call(TASKS + "/" + task_id)

    def chat(self, body):
        return call(CHAT, body, timeout=400)

    def download(self, url, dest):
        return download(url, dest)
