"""Real ffmpeg export of a tiny synthetic film: any length/fps, with and without the logo overlay."""
import importlib.util, json, subprocess
from pathlib import Path
import pytest

from harness import media

try:
    media.ffmpeg(); HAVE = True
except RuntimeError:
    HAVE = False

SRV = Path(__file__).resolve().parents[1] / 'creative_workflow' / 'server.py'
spec = importlib.util.spec_from_file_location('studio_server_e2e', SRV)
app = importlib.util.module_from_spec(spec); spec.loader.exec_module(app)
pytestmark = pytest.mark.skipif(not HAVE, reason='ffmpeg with libx264 needed')


def make_project(tmp, fps, frames_each, logo):
    data = tmp / 'data'; (data / 'uploads').mkdir(parents=True)
    ff = media.ffmpeg(); secs = sum(frames_each) / fps + 1
    master = data / 'master.mp4'
    subprocess.run([ff, '-v', 'error', '-y', '-f', 'lavfi', '-i', f'testsrc=s=320x180:r={fps}:d={secs}', '-f', 'lavfi', '-i', f'sine=frequency=440:d={secs}',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', str(master)], check=True)
    subprocess.run([ff, '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=red:s=64x64', '-frames:v', '1', str(data / 'uploads' / 'logo.png')], check=True)
    shots, start = [], 0
    for i, n in enumerate(frames_each):
        shots.append({'id': f'S{i}', 'frames': n, 'start_frame': start, 'selected': 'original', 'takes': []}); start += n
    p = {'fps': fps, 'duration_frames': str(start), 'master': str(master), 'shots': shots, 'assets': [], 'events': [], 'studies': {},
         'exports': [{'id': 'e1', 'status': 'running'}]}
    if logo: p['logo'] = {'file': 'uploads/logo.png', 'position': 'top-left', 'width': 60}
    (data / 'project.json').write_text(json.dumps(p))
    return data, p


def run(tmp_path, monkeypatch, fps, frames_each, logo):
    data, p = make_project(tmp_path, fps, frames_each, logo)
    monkeypatch.setattr(app, 'DATA', data.resolve()); monkeypatch.setattr(app, 'PROJECT', data / 'project.json')
    (data / 'exports').mkdir()
    app.export_work('e1', json.loads((data / 'project.json').read_text()), preview=True)
    return json.loads((data / 'project.json').read_text())['exports'][0], data


@pytest.mark.parametrize('fps,frames', [(24, [24, 24]), (30, [15, 30, 15]), (25, [50])])
def test_export_any_length_and_fps(tmp_path, monkeypatch, fps, frames):
    e, data = run(tmp_path, monkeypatch, fps, frames, logo=False)
    assert e['status'] == 'succeeded', e
    v = next(s for s in e['probe']['streams'] if s['codec_type'] == 'video')
    assert int(v['nb_frames']) == sum(frames) and v['r_frame_rate'] == f'{fps}/1'


def test_export_with_logo_changes_pixels(tmp_path, monkeypatch):
    a, da = run(tmp_path / 'a', monkeypatch, 24, [24], logo=False) if (tmp_path / 'a').mkdir() is None else (None, None)
    b, db = run(tmp_path / 'b', monkeypatch, 24, [24], logo=True) if (tmp_path / 'b').mkdir() is None else (None, None)
    assert a['status'] == 'succeeded' and b['status'] == 'succeeded', (a, b)
    def corner(path):
        r = subprocess.run([media.ffmpeg(), '-v', 'error', '-i', str(path), '-vf', 'select=eq(n\\,0),crop=40:40:20:20', '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True)
        px = r.stdout; return px[0], px[1], px[2]
    pa, pb = corner(da / a['file']), corner(db / b['file'])
    assert pa != pb and pb[0] > 200 and pb[1] < 80   # red logo sits in the top-left corner


def test_mismatched_lengths_fail_clearly(tmp_path, monkeypatch):
    data, p = make_project(tmp_path, 24, [24], False)
    p['duration_frames'] = '99'; (data / 'project.json').write_text(json.dumps(p))
    monkeypatch.setattr(app, 'DATA', data.resolve()); monkeypatch.setattr(app, 'PROJECT', data / 'project.json')
    (data / 'exports').mkdir()
    app.export_work('e1', p, preview=True)
    e = json.loads((data / 'project.json').read_text())['exports'][0]
    assert e['status'] == 'failed' and 'add up' in e['error']
