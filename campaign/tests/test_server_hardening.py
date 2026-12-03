"""Server hardening tests. No network, no paid APIs, no API keys."""
import http.client, importlib.util, json, threading
from http.server import ThreadingHTTPServer
from pathlib import Path
import pytest

SRV = Path(__file__).resolve().parents[1] / 'creative_workflow' / 'server.py'
spec = importlib.util.spec_from_file_location('studio_server_hard', SRV)
app = importlib.util.module_from_spec(spec); spec.loader.exec_module(app)


@pytest.fixture
def srv(tmp_path, monkeypatch):
    data = tmp_path / 'data'; data.mkdir()
    (data / 'secret.txt').write_text('hello')
    (tmp_path / 'outside.txt').write_text('nope')
    proj = {'title': 't', 'brand': '', 'product': '', 'idea': '', 'style': '', 'assets': [], 'shots': [], 'events': [], 'exports': [], 'studies': {}, 'master': ''}
    (data / 'project.json').write_text(json.dumps(proj))
    monkeypatch.setattr(app, 'DATA', data.resolve())
    monkeypatch.setattr(app, 'PROJECT', data / 'project.json')
    monkeypatch.setattr(app.provider, 'submit_video', lambda b: (_ for _ in ()).throw(AssertionError('paid call')))
    s = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s.server_address[1], data
    s.shutdown(); s.server_close()


def req(port, method, path, body=None, headers=None):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
    c.request(method, path, body=body, headers=headers or {})
    r = c.getresponse(); d = r.read(); c.close()
    return r.status, d


def test_media_serves_data_file(srv):
    port, _ = srv
    assert req(port, 'GET', '/media/secret.txt') == (200, b'hello')


@pytest.mark.parametrize('path', ['/media/../outside.txt', '/media/%2e%2e/outside.txt', '/media/..%2foutside.txt', '/media/%00x', '/../../etc/passwd', '/%2e%2e/%2e%2e/etc/passwd'])
def test_traversal_blocked(srv, path):
    port, _ = srv
    st, d = req(port, 'GET', path)
    assert st in (400, 404) and b'nope' not in d and b'root:' not in d


def test_range_requests(srv):
    port, _ = srv
    assert req(port, 'GET', '/media/secret.txt', headers={'Range': 'bytes=1-2'}) == (206, b'el')
    assert req(port, 'GET', '/media/secret.txt', headers={'Range': 'bytes=99-'})[0] == 416
    assert req(port, 'GET', '/media/secret.txt', headers={'Range': 'garbage'})[0] == 416


def test_bad_json_and_non_object_rejected(srv):
    port, _ = srv
    for body in (b'{bad', b'[1,2]', b'"x"', b'\xff\xfe'):
        st, d = req(port, 'POST', '/api/brief', body, {'Content-Length': str(len(body))})
        assert st == 400 and b'error' in d


def test_negative_content_length(srv):
    port, _ = srv
    st, _ = req(port, 'POST', '/api/brief', b'{}', {'Content-Length': '-5'})
    assert st == 400


def test_foreign_origin_and_host_rejected(srv):
    port, _ = srv
    assert req(port, 'POST', '/api/brief', b'{}', {'Origin': 'http://evil.example'})[0] == 400
    assert req(port, 'GET', '/api/project', headers={'Host': 'evil.example'})[0] == 400
    assert req(port, 'POST', '/api/brief', b'{"title":"x"}')[0] == 200


def test_missing_and_corrupt_project_give_json_error(srv):
    port, data = srv
    (data / 'project.json').write_text('{oops')
    st, d = req(port, 'GET', '/api/project')
    assert st == 400 and b'corrupt' in d
    (data / 'project.json').unlink()
    st, d = req(port, 'GET', '/api/project')
    assert st == 400 and b'missing' in d


def test_upload_rejects_bad_extension_and_bad_base64(srv):
    port, _ = srv
    import base64
    ok = base64.b64encode(b'x').decode()
    for d in ({'name': 'a.exe', 'data': ok}, {'name': 'a.png', 'data': '!!notb64'}, {'name': 'a.png', 'data': ok}, {'name': '../../a.wav', 'data': ''}):
        b = json.dumps(d).encode()
        assert req(port, 'POST', '/api/upload', b, {'Content-Length': str(len(b))})[0] == 400


def test_upload_wav_stays_in_uploads(srv):
    port, data = srv
    import base64
    (data / 'uploads').mkdir()
    b = json.dumps({'name': '../../evil.wav', 'data': base64.b64encode(b'RIFFxxxx').decode()}).encode()
    assert req(port, 'POST', '/api/upload', b, {'Content-Length': str(len(b))})[0] == 200
    assert [p.name for p in (data / 'uploads').iterdir()][0].endswith('.wav')
    assert not (data.parent / 'evil.wav').exists()


def test_write_atomic_leaves_no_tmp(srv):
    _, data = srv
    app.write({'a': 1})
    assert json.loads((data / 'project.json').read_text()) == {'a': 1}
    assert not list(data.glob('*.tmp'))


def test_concurrent_writes_stay_valid_json(srv):
    _, data = srv
    def w(i):
        for _ in range(20): app.write({'i': i, 'pad': 'x' * 5000})
    ts = [threading.Thread(target=w, args=(i,)) for i in range(6)]
    [t.start() for t in ts]; [t.join() for t in ts]
    json.loads((data / 'project.json').read_text())


def test_submit_blocked_without_board_approval_makes_no_paid_call(srv):
    _, data = srv
    p = app.read()
    p['shots'] = [{'id': 'S01', 'frames': 48, 'board': 'b.png', 'board_approved': False, 'approved': False, 'takes': [], 'selected': 'original'}]
    app.write(p)
    with pytest.raises(ValueError):
        app.submit('S01', 'normal')
    with pytest.raises(ValueError):
        app.submit('NOPE', 'normal')


def test_local_rejects_escape(srv):
    with pytest.raises(ValueError):
        app.local('../outside.txt')
    with pytest.raises(ValueError):
        app.local('/etc/passwd')


def test_export_safe_marks_failed_on_crash(srv, monkeypatch):
    p = app.read(); p['exports'] = [{'id': 'e1', 'status': 'running'}]; app.write(p)
    monkeypatch.setattr(app, 'export_work', lambda *a: (_ for _ in ()).throw(RuntimeError('boom')))
    app.export_safe('e1', {}, True)
    assert app.read()['exports'][0]['status'] == 'failed'
