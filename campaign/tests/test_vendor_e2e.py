"""Whole-path tests against a local stand-in for each vendor's HTTP API.

A real HTTP server answers in the shape each vendor's public docs describe (auth header, field names and
types, status words, two-step downloads). The studio's real server code submits, polls, downloads, reviews,
and chains through it, and real ffmpeg makes the videos. What this proves: our code speaks the documented
shape and survives its quirks. What it cannot prove: that the vendor still behaves as documented.

Chaining check: the mock vendor's video is RED then BLUE at the end. When shot B chains from shot A, the
image the vendor receives for B must be blue (A's real last frame), not the red approved still.
"""
import base64, http.client, importlib.util, io, json, subprocess, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import pytest
from PIL import Image

from harness import adapters, media

try:
    media.ffmpeg(); HAVE = True
except RuntimeError:
    HAVE = False
pytestmark = pytest.mark.skipif(not HAVE, reason='ffmpeg with libx264 needed')

SRV = Path(__file__).resolve().parents[1] / 'creative_workflow' / 'server.py'
spec = importlib.util.spec_from_file_location('studio_server_vendor', SRV)
app = importlib.util.module_from_spec(spec); spec.loader.exec_module(app)
EX = Path(__file__).resolve().parents[1] / 'harness' / 'examples'


def png_bytes(color):
    b = io.BytesIO(); Image.new('RGB', (64, 36), color).save(b, 'PNG'); return b.getvalue()


def make_video(path):
    """1s red, then 1s pure blue at the end (24 fps)."""
    ff = media.ffmpeg()
    subprocess.run([ff, '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=red:s=128x72:r=24:d=1', '-f', 'lavfi', '-i', 'color=c=blue:s=128x72:r=24:d=1',
                    '-filter_complex', '[0][1]concat=n=2:v=1:a=0', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(path)], check=True)


def decode_image(value):
    assert value.startswith('data:image/'), value[:40]
    return Image.open(io.BytesIO(base64.b64decode(value.split(',', 1)[1]))).convert('RGB')


def dominant(img):
    r, g, b = img.resize((1, 1)).getpixel((0, 0))
    return 'blue' if b > 150 and r < 100 else 'red' if r > 150 and b < 100 else f'other{(r, g, b)}'


class Vendor:
    """One local server pretending to be Runway, Luma, MiniMax and Kling at once (paths are unique)."""
    def __init__(self, video):
        self.video, self.seen, self.polls = video, [], {}
        v = self
        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def send(self, obj, code=200):
                raw = json.dumps(obj).encode(); self.send_response(code); self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(raw))); self.end_headers(); self.wfile.write(raw)
            def body(self):
                n = int(self.headers.get('Content-Length') or 0); return json.loads(self.rfile.read(n) or b'{}')
            def tick(self, tid):  # queued, then running, then done
                v.polls[tid] = v.polls.get(tid, 0) + 1; return v.polls[tid]
            def do_GET(self):
                p = self.path
                if p == '/video.mp4':
                    raw = Path(v.video).read_bytes(); self.send_response(200); self.send_header('Content-Type', 'video/mp4')
                    self.send_header('Content-Length', str(len(raw))); self.end_headers(); self.wfile.write(raw); return
                if p.startswith('/v1/tasks/'):  # runway
                    assert self.headers['Authorization'] == 'Bearer rk' and self.headers['X-Runway-Version']
                    n = self.tick(p); st = ['PENDING', 'RUNNING', 'SUCCEEDED'][min(n - 1, 2)]
                    return self.send({'id': p.split('/')[-1], 'status': st, 'output': [f'http://127.0.0.1:{v.port}/video.mp4'] if st == 'SUCCEEDED' else None})
                if p.startswith('/dream-machine/v1/generations/'):  # luma
                    assert self.headers['Authorization'] == 'Bearer lk'
                    n = self.tick(p); st = ['queued', 'dreaming', 'completed'][min(n - 1, 2)]
                    return self.send({'state': st, 'assets': {'video': f'http://127.0.0.1:{v.port}/video.mp4'} if st == 'completed' else None})
                if p.startswith('/v1/query/video_generation'):  # minimax: success gives only a file id
                    assert self.headers['Authorization'] == 'Bearer mk'
                    n = self.tick(p); st = ['Preparing', 'Processing', 'Success'][min(n - 1, 2)]
                    return self.send({'status': st, 'file_id': '77' if st == 'Success' else None, 'base_resp': {'status_code': 0, 'status_msg': 'success'}})
                if p.startswith('/v1/files/retrieve'):
                    assert 'file_id=77' in p and self.headers['Authorization'] == 'Bearer mk'
                    return self.send({'file': {'download_url': f'http://127.0.0.1:{v.port}/video.mp4'}, 'base_resp': {'status_code': 0}})
                if p.startswith('/v1/videos/image2video/'):  # kling
                    auth = self.headers['Authorization']; assert auth.startswith('Bearer ') and auth.count('.') == 2   # a signed JWT
                    n = self.tick(p); st = ['submitted', 'processing', 'succeed'][min(n - 1, 2)]
                    return self.send({'code': 0, 'message': 'ok', 'data': {'task_status': st, 'task_result': {'videos': [{'url': f'http://127.0.0.1:{v.port}/video.mp4'}]} if st == 'succeed' else {}}})
                self.send({'error': 'nope'}, 404)
            def do_POST(self):
                b = self.body(); v.seen.append((self.path, b))
                if self.path == '/v1/image_to_video':
                    assert self.headers['Authorization'] == 'Bearer rk'
                    if not isinstance(b.get('duration'), int) or b['duration'] not in (5, 10): return self.send({'error': 'bad duration'}, 400)
                    if not b.get('promptImage', '').startswith('data:image/') or not b.get('promptText'): return self.send({'error': 'missing input'}, 400)
                    if b['ratio'] not in ('1280:720', '720:1280', '960:960'): return self.send({'error': 'bad ratio'}, 400)
                    return self.send({'id': 'rw1'})
                if self.path == '/dream-machine/v1/generations':
                    assert self.headers['Authorization'] == 'Bearer lk'
                    if b.get('duration') not in ('5s', '9s') or b.get('model') != 'ray-2' or 'keyframes' in b: return self.send({'error': 'bad'}, 400)
                    return self.send({'id': 'lm1', 'state': 'queued'})
                if self.path == '/v1/video_generation':
                    assert self.headers['Authorization'] == 'Bearer mk'
                    if not isinstance(b.get('duration'), int): return self.send({'base_resp': {'status_code': 2013, 'status_msg': 'invalid params'}})  # error inside HTTP 200
                    return self.send({'task_id': 'mm1', 'base_resp': {'status_code': 0, 'status_msg': 'success'}})
                if self.path == '/v1/videos/image2video':
                    auth = self.headers['Authorization']; assert auth.startswith('Bearer ') and auth.count('.') == 2
                    if not isinstance(b.get('duration'), str) or b.get('model_name') != 'kling-v2-master': return self.send({'code': 1201, 'message': 'invalid'}, 400)
                    return self.send({'code': 0, 'message': 'ok', 'data': {'task_id': 'kl1'}})
                self.send({'error': 'nope'}, 404)
        self.httpd = ThreadingHTTPServer(('127.0.0.1', 0), H); self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self): self.httpd.shutdown(); self.httpd.server_close()


def load_config(name, port):
    text = (EX / f'{name}.json').read_text()
    for host in ('https://api.dev.runwayml.com', 'https://api.lumalabs.ai', 'https://api.minimax.io', 'https://api.klingai.com'):
        text = text.replace(host, f'http://127.0.0.1:{port}')
    return json.loads(text)


@pytest.fixture
def world(tmp_path, monkeypatch):
    for k, v in {'RUNWAY_API_KEY': 'rk', 'LUMA_API_KEY': 'lk', 'MINIMAX_API_KEY': 'mk', 'KLING_ACCESS_KEY': 'ak', 'KLING_SECRET_KEY': 'sk'}.items():
        monkeypatch.setenv(k, v)
    video = tmp_path / 'vendor.mp4'; make_video(video)
    vendor = Vendor(video)
    data = tmp_path / 'data'; (data / 'uploads').mkdir(parents=True)
    (data / 'uploads' / 'boardA.png').write_bytes(png_bytes('red')); (data / 'uploads' / 'boardB.png').write_bytes(png_bytes('red'))
    shots = [{'id': 'A', 'title': 'A', 'action': 'a', 'camera': 'c', 'continuity': 'k', 'frames': 24, 'start_frame': 0, 'board': 'uploads/boardA.png', 'board_approved': True,
              'approved': False, 'selected': 'original', 'takes': [], 'reference_ids': [], 'source_duration': 5},
             {'id': 'B', 'title': 'B', 'action': 'b', 'camera': 'c', 'continuity': 'k', 'frames': 24, 'start_frame': 24, 'board': 'uploads/boardB.png', 'board_approved': True,
              'approved': False, 'selected': 'original', 'takes': [], 'reference_ids': [], 'source_duration': 5, 'chain_previous': True}]
    proj = {'title': 't', 'brand': '', 'product': '', 'idea': '', 'style': '', 'fps': '24', 'width': '1280', 'height': '720', 'duration_frames': '48',
            'master': '', 'assets': [], 'shots': shots, 'events': [], 'exports': [], 'studies': {}}
    (data / 'project.json').write_text(json.dumps(proj))
    monkeypatch.setattr(app, 'DATA', data.resolve()); monkeypatch.setattr(app, 'PROJECT', data / 'project.json')
    srv = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield vendor, srv.server_address[1], data
    srv.shutdown(); srv.server_close(); vendor.close()


def call(port, method, path, body=None):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=60)
    c.request(method, path, body=json.dumps(body) if body is not None else None,
              headers={'Content-Type': 'application/json', 'Origin': f'http://127.0.0.1:{port}'} if body is not None else {})
    r = c.getresponse(); return r.status, json.loads(r.read() or b'{}')


def use(monkeypatch, name, vendor):
    ad = adapters.GenericAdapter(load_config(name, vendor.port))
    monkeypatch.setattr(app, 'ADAPTER', ad); monkeypatch.setattr(app, 'provider', app.AdapterProvider(ad))


def edit(port, shot, body):
    st, r = call(port, 'POST', f'/api/shots/{shot}/edit', body); assert st == 200, r
    st, r = call(port, 'POST', f'/api/shots/{shot}/board', {'note': 'checked'}); assert st == 200, r   # any edit resets the board approval


def finish_take(port, shot):
    st, sub = call(port, 'POST', f'/api/shots/{shot}/submit', {})
    assert st == 200, sub
    for _ in range(6):
        st, t = call(port, 'POST', f'/api/shots/{shot}/poll/{sub["id"]}', {})
        assert st == 200, t
        if t['status'] == 'succeeded': return sub['id'], t
    raise AssertionError('never finished: ' + json.dumps(t))


@pytest.mark.parametrize('name,seconds', [('runway', 5), ('minimax', 6), ('kling', 5)])
def test_each_vendor_full_path(world, monkeypatch, name, seconds):
    vendor, port, data = world
    use(monkeypatch, name, vendor)
    edit(port, 'A', {'source_duration': seconds})
    rid, take = finish_take(port, 'A')
    f = data / take['file']
    assert f.is_file() and f.stat().st_size > 1000
    probe = json.loads(subprocess.check_output([media.ffprobe(), '-v', 'error', '-show_entries', 'stream=codec_name,nb_frames', '-of', 'json', str(f)]))
    assert probe['streams'][0]['codec_name'] == 'h264'
    assert f.read_bytes() == Path(vendor.video).read_bytes(), 'downloaded bytes differ from what the vendor served'
    assert take['sha256'] and vendor.seen, 'request never reached the vendor'


def test_text_only_model_is_refused_before_any_spend(world, monkeypatch):
    vendor, port, data = world
    use(monkeypatch, 'luma', vendor)   # Luma's config cannot carry the approved still (it wants public URLs)
    st, r = call(port, 'POST', '/api/shots/A/submit', {})
    assert st == 400 and 'no first-frame input' in r['error'], r
    assert vendor.seen == []


def test_vendor_rejection_is_failed_not_uncertain(world, monkeypatch):
    vendor, port, data = world
    use(monkeypatch, 'runway', vendor)
    ad = app.ADAPTER
    ad.cfg['submit']['body']['duration'] = '${seconds|str}'              # wrong type on purpose
    st, r = call(port, 'POST', '/api/shots/A/submit', {})
    assert st == 400 and 'rejected' in r['error'].lower(), r
    take = json.loads((data / 'project.json').read_text())['shots'][0]['takes'][-1]
    assert take['status'] == 'failed'                                     # definite 4xx: safe to fix and submit again
    ad.cfg['submit']['body']['duration'] = '${seconds}'
    st, r = call(port, 'POST', '/api/shots/A/submit', {}); assert st == 200, r


def test_error_inside_http_200_is_a_rejection(world, monkeypatch):
    vendor, port, data = world
    use(monkeypatch, 'minimax', vendor)
    app.ADAPTER.cfg['submit']['body']['duration'] = '${seconds|str}'     # minimax wants an int; vendor answers 200 with an error code
    st, r = call(port, 'POST', '/api/shots/A/submit', {})
    assert st == 400 and 'invalid params' in r['error'], r
    assert json.loads((data / 'project.json').read_text())['shots'][0]['takes'][-1]['status'] == 'failed'


def test_refused_connection_is_a_clean_failure(world, monkeypatch):
    vendor, port, data = world
    use(monkeypatch, 'runway', vendor); vendor.close()               # nothing listening: nothing was sent, safe to retry
    st, r = call(port, 'POST', '/api/shots/A/submit', {})
    assert st == 400 and 'nothing was sent' in r['error'], r
    assert json.loads((data / 'project.json').read_text())['shots'][0]['takes'][-1]['status'] == 'failed'


@pytest.mark.parametrize('mode', ['http500', 'http503', 'http429', 'hang'])
def test_ambiguous_failures_are_uncertain_and_block_resubmit(world, monkeypatch, mode):
    import time
    vendor, port, data = world
    use(monkeypatch, 'runway', vendor)
    app.ADAPTER.http = lambda m, u, h, b=None: adapters.GenericAdapter._http(m, u.replace('/v1/image_to_video', '/boom/' + mode), h, b, timeout=1)
    orig = Vendor.__init__
    # teach the vendor a /boom/<mode> route
    handler = vendor.httpd.RequestHandlerClass
    def do_POST(self, _orig=handler.do_POST):
        if self.path.startswith('/boom/'):
            self.body(); m = self.path.split('/')[-1]
            if m == 'hang': time.sleep(2.5); return
            return self.send({'error': 'x'}, int(m.replace('http', '')))
        return _orig(self)
    handler.do_POST = do_POST
    st, r = call(port, 'POST', '/api/shots/A/submit', {})
    assert st == 400 and 'uncertain' in r['error'].lower(), r
    assert json.loads((data / 'project.json').read_text())['shots'][0]['takes'][-1]['status'] == 'submit_unknown'
    st, r = call(port, 'POST', '/api/shots/A/submit', {})
    assert st == 400 and 'pending or uncertain' in r['error']


def test_key_echoed_by_vendor_is_redacted(world, monkeypatch):
    vendor, port, data = world
    use(monkeypatch, 'runway', vendor)
    monkeypatch.setenv('RUNWAY_API_KEY', 'rk-very-secret-key')
    handler = vendor.httpd.RequestHandlerClass
    def do_POST(self):
        self.body(); self.send({'error': 'bad auth ' + self.headers['Authorization']}, 401)
    monkeypatch.setattr(handler, 'do_POST', do_POST)
    st, r = call(port, 'POST', '/api/shots/A/submit', {})
    assert st == 400 and 'rk-very-secret-key' not in json.dumps(r) and '[REDACTED]' in r['error'], r
    assert 'rk-very-secret-key' not in (data / 'project.json').read_text()


def test_chaining_sends_the_real_last_frame_of_the_previous_take(world, monkeypatch):
    vendor, port, data = world
    use(monkeypatch, 'runway', vendor)
    # Shot A: the vendor receives the approved (red) still.
    rid, _ = finish_take(port, 'A')
    path, body = vendor.seen[-1]
    assert dominant(decode_image(body['promptImage'])) == 'red'
    # Approve A's take. Shot B asks to chain, so it must start from A's real last frame (blue), not B's red still.
    st, r = call(port, 'POST', '/api/shots/A/review', {'decision': 'approve', 'take': rid, 'note': 'good'}); assert st == 200, r
    finish_take(port, 'B')
    path, body = vendor.seen[-1]
    assert dominant(decode_image(body['promptImage'])) == 'blue', 'B did not start from the previous take\'s last frame'
    # Turn chaining off: B goes back to its own approved still (red).
    edit(port, 'B', {'chain_previous': False})
    finish_take(port, 'B')
    assert dominant(decode_image(vendor.seen[-1][1]['promptImage'])) == 'red'


def test_vertical_project_sends_vertical_shape(world, monkeypatch):
    vendor, port, data = world
    use(monkeypatch, 'runway', vendor)
    pj = json.loads((data / 'project.json').read_text()); pj['width'], pj['height'] = '1080', '1920'
    (data / 'project.json').write_text(json.dumps(pj))
    finish_take(port, 'A')
    assert vendor.seen[-1][1]['ratio'] == '720:1280'
