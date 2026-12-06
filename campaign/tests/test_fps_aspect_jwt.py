"""The studio follows each project's own frame rate, length and shape; adapter helpers behave."""
import base64, hashlib, hmac, importlib.util, json, re
from pathlib import Path
import pytest
from harness import adapters

SRV = Path(__file__).resolve().parents[1] / 'creative_workflow' / 'server.py'
spec = importlib.util.spec_from_file_location('studio_server_fps', SRV)
app = importlib.util.module_from_spec(spec); spec.loader.exec_module(app)
STATIC = SRV.parent / 'static'


def test_fps_and_ratio_helpers():
    assert app.fps_of({'fps': '30'}) == 30 and app.fps_of({'fps': 25.0}) == 25 and app.fps_of({}) == 24 and app.fps_of({'fps': 'x'}) == 24
    assert app.ratio_of({'width': '1080', 'height': '1920'}) == '9:16'
    assert app.ratio_of({'width': '1280', 'height': '720'}) == '16:9'
    assert app.ratio_of({'width': '1000', 'height': '1000'}) == '1:1'
    assert app.ratio_of({'width': '2560', 'height': '1080'}) == '21:9'
    assert app.ratio_of({}) == '16:9'
    assert app.out_size({'width': '1080', 'height': '1920'}, True) == (720, 1280)
    assert app.out_size({'width': '1280', 'height': '720'}, False) == (3840, 2160)


def test_page_has_no_fixed_length_or_fps():
    js = (STATIC / 'app.js').read_text(); html = (STATIC / 'index.html').read_text()
    assert '/24' not in js, 'app.js still divides by a fixed 24 fps'
    assert not re.search(r'30[ -]SEC|30-second', html), 'index.html still says 30 seconds'
    for needle in ('spec-len', 'spec-fps', 'shot-secs', 'side-sub'):
        assert f'id="{needle}"' in html and needle in js


def test_draft_resolution_is_cheapest_the_model_offers(monkeypatch):
    assert app.draft_resolution() == '480p'
    for cfg, want in (({'resolutions': ['1080p', '720p', '540p']}, '540p'), ({'resolutions': ['768p', '1080p']}, '768p')):
        ad = adapters.GenericAdapter({'name': 'm', 'capabilities': cfg, 'submit': {}, 'poll': {}})
        monkeypatch.setattr(app, 'ADAPTER', ad)
        assert app.draft_resolution() == want


def test_pixel_size_and_string_filter():
    assert adapters.pixel_size('16:9', '720p') == (1280, 720)
    assert adapters.pixel_size('9:16', '720p') == (720, 1280)
    assert adapters.pixel_size('1:1', '768p') == (768, 768)
    assert adapters.pixel_size(None, None) == (None, None)
    assert adapters.GenericAdapter._fill({'d': '${n|str}', 'e': '${n}'}, {'n': 5}) == {'d': '5', 'e': 5}


def test_jwt_is_a_valid_signed_token(monkeypatch):
    monkeypatch.setenv('AK', 'access'); monkeypatch.setenv('SK', 'secret')
    tok = adapters._jwt('AK', 'SK'); h, p, s = tok.split('.')
    pad = lambda x: x + '=' * (-len(x) % 4)
    assert json.loads(base64.urlsafe_b64decode(pad(h))) == {'alg': 'HS256', 'typ': 'JWT'}
    claims = json.loads(base64.urlsafe_b64decode(pad(p))); assert claims['iss'] == 'access' and claims['exp'] > claims['nbf']
    assert base64.urlsafe_b64decode(pad(s)) == hmac.new(b'secret', f'{h}.{p}'.encode(), hashlib.sha256).digest()
    monkeypatch.delenv('SK')
    with pytest.raises(Exception, match='KLING|SK'): adapters._jwt('AK', 'SK')


def test_http_errors_hide_keys_and_classify(monkeypatch):
    import io
    from urllib.error import HTTPError
    def boom(*a, **k): raise HTTPError('u', 401, 'x', {}, io.BytesIO(b'bad token sk-secret-123'))
    monkeypatch.setattr('urllib.request.urlopen', boom)
    with pytest.raises(Exception) as e: adapters.GenericAdapter._http('POST', 'http://x', {'Authorization': 'Bearer sk-secret-123'}, {})
    assert 'sk-secret-123' not in str(e.value) and e.value.rejected is True
    def t(*a, **k): raise HTTPError('u', 503, 'x', {}, io.BytesIO(b'busy'))
    monkeypatch.setattr('urllib.request.urlopen', t)
    with pytest.raises(Exception) as e: adapters.GenericAdapter._http('POST', 'http://x', {}, {})
    assert e.value.rejected is False       # a 5xx may have been accepted: stays "uncertain"
