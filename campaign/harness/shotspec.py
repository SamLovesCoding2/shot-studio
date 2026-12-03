"""Compile a structured shot into a ModelArk Seedance 2.5 draft request."""
import re
from pathlib import Path
from .providers import data_url
import hashlib


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

MAX_WORDS = 340
NO_MUSIC = 'No music, no BGM, no score, no instrumental, no ambient pad'
PHRASE = {'push_in': 'a push-in', 'pull_back': 'a pull-back', 'lateral_track': 'a sideways tracking shot', 'arc': 'an arc move', 'whip': 'a whip pan', 'tilt': 'a tilt', 'locked': 'a locked-off shot'}


def camera_sentence(c):
    bits = [f"Camera: one continuous {PHRASE[c['move']]}" + (f" at {c['speed']} speed" if c.get('speed') else '')]
    if c.get('axis'): bits.append(c['axis'])
    if c.get('lens'): bits.append(c['lens'])
    if c.get('start') and c.get('end'): bits.append(f"from {c['start']} to {c['end']}")
    return ', '.join(bits) + '.'


MOVES = {'push_in', 'pull_back', 'lateral_track', 'arc', 'whip', 'tilt', 'locked'}


def compile_shot(shot, assets, root, model, style):
    """Return prompt, body and provenance for the shot's declared inputs."""
    root = Path(root)
    seconds = shot['generation_seconds']
    if not isinstance(seconds, int) or not 4 <= seconds <= 30:
        raise ValueError('generation_seconds must be an integer from 4 to 30')
    if not 0 < shot['final_seconds'] <= seconds:
        raise ValueError('final duration exceeds generated duration')
    camera = shot['camera']
    if camera['move'] not in MOVES:
        raise ValueError('exactly one supported camera move is required')
    refs = shot.get('references', [])
    pinned = shot.get('pinned', {})
    first, last, video = (pinned.get(k) for k in ('first_frame','last_frame','reference_video'))
    if last and not first:
        raise ValueError('last_frame requires first_frame')
    if (first or last) and (refs or video):
        raise ValueError('pinned frames cannot be combined with reference media')
    if len(refs) + bool(video) > 5:
        raise ValueError('at most five reference assets')
    if any(not ref.get('role') for ref in refs):
        raise ValueError('every reference requires a role')
    prev = 0
    for beat in shot['beats']:
        start, end = beat['t']
        if start < prev or end <= start or end > seconds:
            raise ValueError('invalid or unordered beat times')
        prev = end
    sound = shot.get('sound', {})
    music_off = sound.get('native_audio') and not sound.get('music', False)
    text = []
    if music_off:
        text.append(NO_MUSIC + '.')
    text.append(shot['intent'])
    for i, ref in enumerate(refs, 1):
        text.append(f"@Image {i}: {ref['role']}" + (f"; do not copy {ref['avoid']}" if ref.get('avoid') else '') + '.')
    if video:
        text.append('@Video 1: camera movement only, not scene content.')
    text.extend(f"{b['t'][0]}-{b['t'][1]}s: {b['text']}" for b in shot['beats'])
    text.append(camera_sentence(camera))
    for who, how in shot.get('performance', {}).items():
        text.append(f"Performance, {who}: {how}.")
    for d in sound.get('dialogue', []):
        text.append(f"{d['speaker']}: {{{d['line']}}}" + (f" ({d['delivery']})." if d.get('delivery') else '.'))
    if sound.get('markers'):
        text.append('Sound: ' + ', '.join(sound['markers']) + '.')
    text.append(style)
    if shot.get('negative'):
        text.append('Constraints: ' + '; '.join(shot['negative']) + '.')
    if music_off:
        text.append(NO_MUSIC + '.')
    binding, content = [], []
    prompt = ' '.join(text)
    if len(re.findall(r"\b[\w'-]+\b", prompt)) >= MAX_WORDS:
        raise ValueError(f'compiled prompt must be under {MAX_WORDS} words')
    content.append({'type':'text', 'text':prompt})
    def bind(asset_id, role, index=None):
        asset = assets[asset_id]
        path = root / asset['path']
        if not path.is_file():
            raise ValueError(f'missing reference: {asset_id}')
        if asset.get('multi_view'):
            raise ValueError(f'multi-view reference must be split: {asset_id}')
        binding.append({'id':asset_id,'role':role,'path':str(path),'sha256':file_sha(path),'index':index})
        content.append({'type':'image_url','image_url':{'url':data_url(path)},'role':role})
    if first:
        bind(first, 'first_frame')
        if last: bind(last, 'last_frame')
    else:
        for i, ref in enumerate(refs, 1): bind(ref['id'], 'reference_image', i)
    if video:
        asset = assets[video]
        if asset.get('url', '').startswith('https://'):
            vurl, extra = asset['url'], {'url': asset['url']}
        elif asset.get('path') and (root / asset['path']).is_file():   # local greybox previs, sent inline
            vp = root / asset['path']; vurl, extra = data_url(vp), {'path': str(vp), 'sha256': file_sha(vp)}
        else:
            raise ValueError('reference video requires a public HTTPS URL or an existing local file')
        content.append({'type':'video_url','video_url':{'url':vurl},'role':'reference_video'})
        binding.append({'id':video,'role':'reference_video','index':1, **extra})
    body = {'model':model, 'content':content, 'ratio':'adaptive' if first else '16:9', 'resolution':'480p', 'duration':seconds, 'draft':True, 'generate_audio':shot.get('sound',{}).get('native_audio',False), 'return_last_frame':True}
    if shot.get('seed') is not None: body['seed'] = shot['seed']
    if refs or video: body['omni_reference_task_type'] = 'reference'
    return prompt, body, binding
