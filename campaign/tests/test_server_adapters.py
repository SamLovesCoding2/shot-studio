"""The server turns its internal request into a non-Seedance model's body and refuses what the model can't do."""
import importlib.util
from pathlib import Path
import pytest

SRV = Path(__file__).resolve().parents[1] / 'creative_workflow' / 'server.py'
spec = importlib.util.spec_from_file_location('studio_server_adapt', SRV)
app = importlib.util.module_from_spec(spec); spec.loader.exec_module(app)

from harness.adapters import GenericAdapter

CFG = {"name": "m", "capabilities": {"durations": [5, 10], "aspect_ratios": ["16:9"], "resolutions": ["720p"]},
       "submit": {"url": "https://a/v", "headers": {}, "body": {"prompt": "${prompt}", "duration": "${seconds}"}, "task_id": "id"},
       "poll": {"url": "https://a/v/${task_id}", "headers": {}, "status": "s", "video_url": "u"}}


def body(seconds=5, res='720p'):
    return ({'content': [{'type': 'text', 'text': 'hello'}], 'ratio': '16:9', 'resolution': res, 'duration': seconds, 'generate_audio': False},
            {'bindings': []})


def test_native_body_for_other_model(monkeypatch):
    monkeypatch.setattr(app, 'ADAPTER', GenericAdapter(CFG, http=lambda *a, **k: {}))
    assert app.native_body(*body()) == {'prompt': 'hello', 'duration': 5}


def test_unsupported_shot_refused_before_paying(monkeypatch):
    monkeypatch.setattr(app, 'ADAPTER', GenericAdapter(CFG, http=lambda *a, **k: {}))
    with pytest.raises(ValueError, match='cannot run the shot'):
        app.native_body(*body(res='480p'))


def test_adapter_provider_shapes(monkeypatch):
    calls = []
    def http(method, url, headers, b=None):
        calls.append(method)
        return {'id': 9} if method == 'POST' else {'s': 'completed', 'u': 'https://x/v.mp4'}
    p = app.AdapterProvider(GenericAdapter(CFG, http=http))
    assert p.submit_video({'prompt': 'x'}) == {'id': '9'}
    r = p.get_task('9')
    assert r['status'] == 'succeeded' and r['content']['video_url'] == 'https://x/v.mp4'
