"""A project can be started from nothing: add shots, choose shape/quality, export without a master film,
and recover honestly after a crash."""
import hashlib, http.client, importlib.util, json, subprocess, threading
from http.server import ThreadingHTTPServer
from pathlib import Path
import pytest

from harness import media

try:
    media.ffmpeg(); HAVE = True
except RuntimeError:
    HAVE = False

SRV = Path(__file__).resolve().parents[1] / 'creative_workflow' / 'server.py'
spec = importlib.util.spec_from_file_location('studio_server_p1', SRV)
app = importlib.util.module_from_spec(spec); spec.loader.exec_module(app)


def blank():
    return {'title': 't', 'brand': '', 'product': '', 'idea': '', 'style': '', 'fps': '24', 'width': '1280', 'height': '720', 'duration_frames': '0',
            'master': '', 'shots': [], 'assets': [], 'studies': {}, 'events': [], 'exports': []}


@pytest.fixture
def world(tmp_path, monkeypatch):
    data = tmp_path / 'data'; data.mkdir()
    (data / 'project.json').write_text(json.dumps(blank()))
    monkeypatch.setattr(app, 'DATA', data.resolve()); monkeypatch.setattr(app, 'PROJECT', data / 'project.json')
    srv = ThreadingHTTPServer(('127.0.0.1', 0), app.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv.server_address[1], data
    srv.shutdown(); srv.server_close()


def call(port, path, body=None):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=30)
    c.request('POST' if body is not None else 'GET', path, body=json.dumps(body) if body is not None else None,
              headers={'Content-Type': 'application/json', 'Origin': f'http://127.0.0.1:{port}'} if body is not None else {})
    r = c.getresponse(); return r.status, json.loads(r.read() or b'{}')


def proj(data): return json.loads((data / 'project.json').read_text())


def test_add_move_delete_and_reflow(world):
    port, data = world
    for t, s in (('One', 5), ('Two', 3), ('Three', 4)):
        st, r = call(port, '/api/shots', {'title': t, 'seconds': s}); assert st == 200, r
    p = proj(data)
    assert [x['id'] for x in p['shots']] == ['S01', 'S02', 'S03']
    assert [x['start_frame'] for x in p['shots']] == [0, 120, 192] and p['duration_frames'] == '288'
    assert p['shots'][1]['source_duration'] == 4          # the model's minimum clip, trimmed in the cut
    call(port, '/api/shots/S03/move', {'direction': 'earlier'})
    assert [x['id'] for x in proj(data)['shots']] == ['S01', 'S03', 'S02']
    assert [x['start_frame'] for x in proj(data)['shots']] == [0, 120, 216]
    assert call(port, '/api/shots/S01/move', {'direction': 'earlier'})[0] == 400
    assert call(port, '/api/shots/S02/delete', {})[0] == 200
    assert [x['id'] for x in proj(data)['shots']] == ['S01', 'S03'] and proj(data)['duration_frames'] == '216'
    st, r = call(port, '/api/shots', {'title': 'x', 'seconds': 0}); assert st == 400
    st, r = call(port, '/api/shots', {'title': 'x', 'seconds': 31}); assert st == 400
    st, r = call(port, '/api/shots', {'title': 'x', 'seconds': 'abc'}); assert st == 400
    call(port, '/api/shots', {'title': 'New'})                 # ids never repeat after a delete
    assert [x['id'] for x in proj(data)['shots']][-1] == 'S04'


def test_master_projects_cannot_add_or_delete(world):
    port, data = world
    p = blank(); p['master'] = '/x.mp4'; p['shots'] = [{'id': 'A', 'frames': 24, 'start_frame': 0, 'takes': [], 'board_approved': False, 'approved': False, 'selected': 'original', 'board': 'x'}]
    (data / 'project.json').write_text(json.dumps(p))
    assert call(port, '/api/shots', {'title': 'n'})[0] == 400
    assert call(port, '/api/shots/A/delete', {})[0] == 400
    assert call(port, '/api/brief', {'fps': 30})[0] == 400   # locked to the master


def test_shape_quality_fps_and_length_edit(world):
    port, data = world
    call(port, '/api/shots', {'title': 'One', 'seconds': 5})
    assert call(port, '/api/brief', {'shape': '9:16', 'quality': '1080p', 'fps': 30})[0] == 200
    p = proj(data)
    assert (p['width'], p['height'], p['final_short'], p['fps']) == ('1080', '1920', 1080, '30')
    assert p['shots'][0]['frames'] == 150 and p['duration_frames'] == '150'      # reflowed to the new frame rate
    assert app.out_size(p, False) == (1080, 1920) and app.out_size(p, True) == (720, 1280)
    assert call(port, '/api/brief', {'shape': '7:5'})[0] == 400
    assert call(port, '/api/brief', {'quality': '8k'})[0] == 400
    assert call(port, '/api/brief', {'fps': 60})[0] == 400
    assert call(port, '/api/shots/S01/edit', {'seconds': 8})[0] == 200
    s = proj(data)['shots'][0]; assert (s['frames'], s['source_duration']) == (240, 8)


def test_no_board_means_no_approval_and_no_submit(world):
    port, data = world
    call(port, '/api/shots', {'title': 'One'})
    st, r = call(port, '/api/shots/S01/board', {'note': 'ok'}); assert st == 400 and 'storyboard image' in r['error']
    p = proj(data); p['shots'][0]['board_approved'] = True; (data / 'project.json').write_text(json.dumps(p))
    st, r = call(port, '/api/shots/S01/submit', {}); assert st == 400 and 'storyboard image' in r['error']


def test_recover_and_resolve(world):
    port, data = world
    p = blank()
    p['shots'] = [{'id': 'A', 'frames': 24, 'start_frame': 0, 'board': 'b', 'board_approved': True, 'approved': False, 'selected': 'original', 'reference_ids': [], 'source_duration': 5,
                   'takes': [{'id': 't1', 'status': 'submitting'}, {'id': 't2', 'status': 'submit_unknown'}, {'id': 't3', 'status': 'succeeded'}]}]
    p['exports'] = [{'id': 'e1', 'status': 'running'}]
    assert app.recover(p) == 2
    assert [t['status'] for t in p['shots'][0]['takes']] == ['submit_unknown', 'submit_unknown', 'succeeded'] and p['exports'][0]['status'] == 'failed'
    (data / 'project.json').write_text(json.dumps(p))
    st, r = call(port, '/api/shots/A/submit', {}); assert st == 400 and 'pending or uncertain' in r['error']
    assert call(port, '/api/shots/A/resolve', {'take': 't1', 'outcome': 'attach', 'task_id': '../bad id'})[0] == 400
    assert call(port, '/api/shots/A/resolve', {'take': 't3', 'outcome': 'not_billed'})[0] == 400      # only uncertain ones
    assert call(port, '/api/shots/A/resolve', {'take': 't1', 'outcome': 'attach', 'task_id': 'cgt-2026-abc123'})[0] == 200
    assert call(port, '/api/shots/A/resolve', {'take': 't2', 'outcome': 'not_billed'})[0] == 200
    t = {x['id']: x for x in proj(data)['shots'][0]['takes']}
    assert (t['t1']['status'], t['t1']['task_id'], t['t2']['status']) == ('submitted', 'cgt-2026-abc123', 'abandoned')
    assert any(e['kind'] == 'submission_resolved' for e in proj(data)['events'])


def test_dirs_are_created_for_first_upload(world):
    port, data = world
    import base64, io
    from PIL import Image
    b = io.BytesIO(); Image.new('RGB', (8, 8), 'red').save(b, 'PNG')
    st, r = call(port, '/api/upload', {'name': 'a.png', 'role': 'Product', 'data': base64.b64encode(b.getvalue()).decode()})
    assert st == 200, r
    assert (data / 'uploads').is_dir()


pytestmark_ffmpeg = pytest.mark.skipif(not HAVE, reason='ffmpeg with libx264 needed')


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def scratch_film(tmp, monkeypatch, fps=24, shape=('1080', '1920'), final_short=1080, audio=None, centre_box=False):
    data = tmp / 'data'; (data / 'runs').mkdir(parents=True); (data / 'exports').mkdir(); (data / 'uploads').mkdir()
    ff = media.ffmpeg(); shots = []
    for i, color in enumerate(('red', 'blue')):
        f = data / 'runs' / f'S{i}.mp4'
        subprocess.run([ff, '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c={color}:s=320x180:r={fps}:d=3' + (',drawbox=x=70:y=0:w=180:h=180:color=red:t=fill' if centre_box else ''), '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(f)], check=True)
        shots.append({'id': f'S{i}', 'frames': 2 * fps, 'start_frame': i * 2 * fps, 'selected': 't', 'takes': [{'id': 't', 'status': 'succeeded', 'file': f'runs/S{i}.mp4', 'sha256': sha(f)}]})
    p = {'fps': str(fps), 'width': shape[0], 'height': shape[1], 'final_short': final_short, 'duration_frames': str(4 * fps), 'master': '', 'shots': shots, 'assets': [], 'events': [], 'studies': {}, 'exports': [{'id': 'e1', 'status': 'running'}]}
    if audio:
        a = data / 'uploads' / 'song.wav'
        subprocess.run([ff, '-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=frequency=440:d=1', str(a)], check=True)   # shorter than the film on purpose
        p['audio'] = {'file': 'uploads/song.wav', 'name': 'song.wav'}
    (data / 'project.json').write_text(json.dumps(p))
    monkeypatch.setattr(app, 'DATA', data.resolve()); monkeypatch.setattr(app, 'PROJECT', data / 'project.json')
    return data


def probe(path):
    z = json.loads(subprocess.check_output([media.ffprobe(), '-v', 'error', '-show_entries', 'stream=codec_type,width,height,nb_frames', '-of', 'json', str(path)]))
    v = next(s for s in z['streams'] if s['codec_type'] == 'video'); return v, any(s['codec_type'] == 'audio' for s in z['streams'])


@pytest.mark.skipif(not HAVE, reason='ffmpeg with libx264 needed')
@pytest.mark.parametrize('audio,expect', [(False, 'silent'), (True, 'asset')])
def test_export_with_no_master_vertical_1080(tmp_path, monkeypatch, audio, expect):
    data = scratch_film(tmp_path, monkeypatch, audio=audio)
    app.export_work('e1', json.loads((data / 'project.json').read_text()), preview=False)
    e = proj(data)['exports'][0]; assert e['status'] == 'succeeded', e
    assert e['audio_source'] == expect
    v, has_audio = probe(data / e['file'])
    assert (int(v['width']), int(v['height']), int(v['nb_frames'])) == (1080, 1920, 96) and has_audio
    if audio: assert e['max_volume_db'] > -50


@pytest.mark.skipif(not HAVE, reason='ffmpeg with libx264 needed')
def test_export_refuses_original_take_without_a_master(tmp_path, monkeypatch):
    data = scratch_film(tmp_path, monkeypatch)
    p = proj(data); p['shots'][1]['selected'] = 'original'; (data / 'project.json').write_text(json.dumps(p))
    app.export_work('e1', p, preview=True)
    e = proj(data)['exports'][0]; assert e['status'] == 'failed' and 'no take yet' in e['error']


@pytest.mark.skipif(not HAVE, reason='ffmpeg with libx264 needed')
def test_wrong_shaped_take_is_cropped_not_stretched(tmp_path, monkeypatch):
    # 16:9 takes, blue with a red 180x180 square in the middle; the square film is cropped to exactly that square.
    data = scratch_film(tmp_path, monkeypatch, shape=('1080', '1080'), final_short=720, centre_box=True)
    app.export_work('e1', json.loads((data / 'project.json').read_text()), preview=True)
    e = proj(data)['exports'][0]; assert e['status'] == 'succeeded', e
    v, _ = probe(data / e['file']); assert (int(v['width']), int(v['height'])) == (720, 720)
    from PIL import Image
    png = tmp_path / 'f.png'
    subprocess.run([media.ffmpeg(), '-v', 'error', '-y', '-i', str(data / e['file']), '-frames:v', '1', str(png)], check=True)
    r, g, b = Image.open(png).convert('RGB').getpixel((4, 4))
    assert r > 200 and b < 80, f'corner is {(r, g, b)}: the frame was stretched, not cropped'


def seeded(data, **shot_over):
    p = blank()
    base = {'frames': 24, 'start_frame': 0, 'board': 'b', 'board_approved': True, 'approved': True, 'selected': 'original', 'reference_ids': [], 'source_duration': 5, 'takes': []}
    p['shots'] = [dict(base, id='A', **shot_over), dict(base, id='B', start_frame=24, chain_previous=True), dict(base, id='C', start_frame=48)]
    p['duration_frames'] = '72'
    (data / 'project.json').write_text(json.dumps(p)); return p


def test_cannot_resolve_a_live_submission(world):
    port, data = world
    seeded(data, takes=[{'id': 't1', 'status': 'submitting'}])
    assert call(port, '/api/shots/A/resolve', {'take': 't1', 'outcome': 'not_billed'})[0] == 400
    assert proj(data)['shots'][0]['takes'][0]['status'] == 'submitting'


def test_task_id_cannot_be_attached_twice(world):
    port, data = world
    seeded(data, takes=[{'id': 't1', 'status': 'submit_unknown'}, {'id': 't2', 'status': 'submit_unknown', 'task_id': None}])
    assert call(port, '/api/shots/A/resolve', {'take': 't1', 'outcome': 'attach', 'task_id': 'task-123'})[0] == 200
    st, r = call(port, '/api/shots/A/resolve', {'take': 't2', 'outcome': 'attach', 'task_id': 'task-123'})
    assert st == 400 and 'already attached' in r['error']


def approvals(data): return [s['approved'] for s in proj(data)['shots']]


def test_approvals_reset_when_timing_shape_or_neighbours_change(world):
    port, data = world
    seeded(data); assert call(port, '/api/brief', {'fps': 30})[0] == 200 and approvals(data) == [False] * 3
    seeded(data); assert call(port, '/api/brief', {'shape': '9:16'})[0] == 200 and approvals(data) == [False] * 3
    seeded(data); assert call(port, '/api/brief', {'shape': '16:9'})[0] == 200 and approvals(data) == [False] * 3   # 1280x720 -> 1920x1080 counts as a change too
    seeded(data); assert call(port, '/api/shots/C/move', {'direction': 'earlier'})[0] == 200
    ids = {s['id']: s['approved'] for s in proj(data)['shots']}   # only a shot that chains from its neighbour is reset
    assert ids['B'] is False and ids['A'] is True and ids['C'] is True


def test_shape_locked_on_master_projects(world):
    port, data = world
    p = seeded(data); p['master'] = '/x.mp4'; (data / 'project.json').write_text(json.dumps(p))
    assert call(port, '/api/brief', {'shape': '9:16'})[0] == 400


@pytest.mark.skipif(not HAVE, reason='ffmpeg with libx264 needed')
def test_export_fails_early_when_take_is_shorter_than_shot(tmp_path, monkeypatch):
    data = scratch_film(tmp_path, monkeypatch)
    p = proj(data); p['shots'][0]['frames'] = 5 * 24; p['duration_frames'] = str(5 * 24 + 48); (data / 'project.json').write_text(json.dumps(p))   # takes are 3s long
    app.export_work('e1', p, preview=True)
    e = proj(data)['exports'][0]; assert e['status'] == 'failed' and 'Generate a longer take' in e['error'], e
