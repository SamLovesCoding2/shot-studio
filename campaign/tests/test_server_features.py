"""Chaining, palette/constraints in the prompt, logo setting and the active-model report. No network, no keys."""
import importlib.util, json
from pathlib import Path
import pytest

SRV = Path(__file__).resolve().parents[1] / 'creative_workflow' / 'server.py'
spec = importlib.util.spec_from_file_location('studio_server_feat', SRV)
app = importlib.util.module_from_spec(spec); spec.loader.exec_module(app)


def test_active_model_reports_unknown_cost_until_priced():
    m = app.active_model({})
    assert m['name'] == 'seedance-2.5' and 'cost unknown' in m['estimate_5s']
    m = app.active_model({'price': {'tokens_per_second': 1000, 'per_token': 0.00001}})
    assert 'tokens' in m['estimate_5s']


def test_chain_frame_none_without_flag_or_previous(tmp_path, monkeypatch):
    monkeypatch.setattr(app, 'DATA', tmp_path)
    p = {'shots': [{'id': 'A', 'takes': [], 'selected': 'original'}, {'id': 'B', 'takes': [], 'selected': 'original', 'chain_previous': True}]}
    assert app.chain_frame(p, p['shots'][0]) is None     # first shot
    assert app.chain_frame(p, p['shots'][1]) is None     # previous has no approved take -> approved still is used
    p['shots'][1]['chain_previous'] = False
    assert app.chain_frame(p, p['shots'][1]) is None


def test_chain_frame_uses_selected_take(tmp_path, monkeypatch):
    monkeypatch.setattr(app, 'DATA', tmp_path.resolve())
    (tmp_path / 'runs').mkdir()
    monkeypatch.setattr(app._media, 'last_frame', lambda src, out: (Path(out).parent.mkdir(parents=True, exist_ok=True), Path(out).write_bytes(b'png'), out)[2])
    (tmp_path / 'runs' / 't1.mp4').write_bytes(b'x')
    t = {'id': 't1', 'status': 'succeeded', 'file': 'runs/t1.mp4'}
    p = {'shots': [{'id': 'A', 'takes': [t], 'selected': 't1'}, {'id': 'B', 'takes': [], 'chain_previous': True}]}
    out = app.chain_frame(p, p['shots'][1])
    assert out.name == 'B-from-A-t1.png' and out.is_file()


import http.client, threading
from http.server import ThreadingHTTPServer


@pytest.fixture
def srv(tmp_path, monkeypatch):
    data = tmp_path / 'data'; data.mkdir()
    proj = {'title': 't', 'brand': '', 'product': '', 'idea': '', 'style': '', 'assets': [{'id': 'a1', 'file': 'uploads/l.png', 'name': 'l', 'kind': 'image'}],
            'shots': [], 'events': [], 'exports': [], 'studies': {}, 'master': ''}
    (data / 'project.json').write_text(json.dumps(proj))
    monkeypatch.setattr(app, 'DATA', data.resolve()); monkeypatch.setattr(app, 'PROJECT', data / 'project.json')
    s = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s.server_address[1], data
    s.shutdown(); s.server_close()


def call(port, method, path, body=None):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
    h = {'Content-Type': 'application/json', 'Origin': f'http://127.0.0.1:{port}'} if body is not None else {}
    c.request(method, path, body=json.dumps(body) if body is not None else None, headers=h)
    r = c.getresponse(); return r.status, json.loads(r.read() or b'{}')


def test_brief_settings_and_project_report(srv):
    port, data = srv
    assert call(port, 'POST', '/api/brief', {'palette': 'warm red and cream', 'price': {'per_second': 0.2},
                                              'logo': {'asset': 'a1', 'position': 'top-right', 'width': 200}})[0] == 200
    st, p = call(port, 'GET', '/api/project')
    assert p['palette'] == 'warm red and cream' and p['logo']['position'] == 'top-right'
    assert p['active_model']['name'] and 'cost' in p['active_model']['estimate_5s'] or 'about' in p['active_model']['estimate_5s']


def test_brief_rejects_bad_settings(srv):
    port, _ = srv
    assert call(port, 'POST', '/api/brief', {'price': {'per_second': -1}})[0] == 400
    assert call(port, 'POST', '/api/brief', {'logo': {'asset': 'nope'}})[0] == 400
    assert call(port, 'POST', '/api/brief', {'logo': {'asset': 'a1', 'position': 'middle'}})[0] == 400
