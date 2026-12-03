import json
import unittest
from pathlib import Path
import tempfile

from harness import adapters
from harness.video_models import VideoRequest, plan


class FakeArk:
    def __init__(self): self.sent = None
    def submit_video(self, body): self.sent = body; return {"id": "t1"}
    def get_task(self, tid): return {"status": "succeeded", "content": {"video_url": "https://x/v.mp4"}}


class SeedanceTests(unittest.TestCase):
    def test_build_submit_poll(self):
        a = adapters.SeedanceAdapter(client=FakeArk())
        body = a.build(VideoRequest("a cat", 5, "16:9", "720p", seed=4))
        self.assertEqual((body["duration"], body["seed"], body["draft"]), (5, 4, True))
        self.assertEqual(a.submit(body), "t1")
        self.assertEqual(a.poll("t1")["status"], "succeeded")

    def test_reference_sets_omni(self):
        with tempfile.TemporaryDirectory() as d:
            img = Path(d) / "a.png"; img.write_bytes(b"\x89PNG")
            body = adapters.SeedanceAdapter(client=FakeArk()).build(VideoRequest("x", 5, "16:9", "720p", reference_images=(str(img),)))
            self.assertEqual(body["omni_reference_task_type"], "reference")


CFG = {"name": "m", "capabilities": {"min_seconds": 5, "max_seconds": 10},
       "error_code": {"path": "base_resp.status_code", "ok": 0, "message": "base_resp.status_msg"},
       "submit": {"url": "https://a/v", "headers": {"Authorization": "Bearer ${MKEY}"},
                  "body": {"prompt": "${prompt}", "duration": "${seconds}", "seed": "${seed}"}, "task_id": "task_id"},
       "poll": {"url": "https://a/v/${task_id}", "headers": {"Authorization": "Bearer ${MKEY}"},
                "status": "state", "video_url": "out.0.url", "error": "err"}}


class GenericTests(unittest.TestCase):
    def setUp(self):
        import os; os.environ["MKEY"] = "k"
        self.calls = []

    def http(self, method, url, headers, body=None):
        self.calls.append((method, url, headers, body))
        if method == "POST":
            return {"task_id": 7, "base_resp": {"status_code": 0}}
        return {"state": "Completed", "out": [{"url": "https://x/y.mp4"}], "base_resp": {"status_code": 0}}

    def test_flow_and_types(self):
        a = adapters.GenericAdapter(CFG, http=self.http)
        body = a.build(VideoRequest("hi", 5))
        self.assertEqual(body, {"prompt": "hi", "duration": 5})  # null seed dropped, int kept as int
        self.assertEqual(a.submit(body), "7")
        r = a.poll("7")
        self.assertEqual((r["status"], r["video_url"]), ("succeeded", "https://x/y.mp4"))
        self.assertEqual(self.calls[1][1], "https://a/v/7")
        self.assertEqual(self.calls[0][2]["Authorization"], "Bearer k")

    def test_error_inside_http_200(self):
        a = adapters.GenericAdapter(CFG, http=lambda *x, **k: {"base_resp": {"status_code": 1026, "status_msg": "sensitive"}})
        with self.assertRaises(Exception) as cm:
            a.submit({})
        self.assertIn("1026", str(cm.exception))

    def test_missing_key_is_clear(self):
        import os; del os.environ["MKEY"]
        with self.assertRaises(Exception) as cm:
            adapters.GenericAdapter(CFG, http=self.http).submit({})
        self.assertIn("MKEY", str(cm.exception))

    def test_status_names(self):
        self.assertEqual([adapters.norm_status(s) for s in ("DREAMING", "RUNNING", "SUCCEEDED", "THROTTLED", "weird")],
                         ["queued", "running", "succeeded", "queued", "running"])

    def test_presets_plan(self):
        p = plan(VideoRequest("x", 12, "16:9", "720p", last_frame="b", first_frame="a"), adapters.PRESETS["runway"])
        self.assertFalse(p.ok)

    def test_load_rejects_unknown(self):
        with self.assertRaises(ValueError):
            adapters.load("nope")


if __name__ == "__main__":
    unittest.main()
