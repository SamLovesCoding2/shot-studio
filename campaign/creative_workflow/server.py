#!/usr/bin/env python3
"""Local creative-review workspace. Paid API calls occur only on explicit submit."""
import shutil,uuid,sys,base64,copy,datetime,hashlib,importlib.util,json,mimetypes,os,re,subprocess,threading,time,urllib.parse,urllib.request
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
ROOT=Path(__file__).resolve().parent; DATA=ROOT/'data'; PROJECT=DATA/'project.json'; LOCK=threading.RLock(); FFMPEG=os.environ.get('FFMPEG') or shutil.which('ffmpeg') or '/opt/homebrew/bin/ffmpeg';FFPROBE=os.environ.get('FFPROBE') or shutil.which('ffprobe') or '/opt/homebrew/bin/ffprobe'
# Reuse the established ModelArk adapter in the existing campaign, not a second API client.
spec=importlib.util.spec_from_file_location('providers',ROOT.parent/'harness/providers.py');providers=importlib.util.module_from_spec(spec);spec.loader.exec_module(providers)
provider=providers.ModelArk()
sys.path.insert(0,str(ROOT.parent))
from harness import adapters as _adapters, video_models as _vm, craft as _craft, media as _media
MODEL_SPEC=os.environ.get('STUDIO_MODEL','seedance')  # 'seedance[:model-id]' or a path to a generic adapter JSON
ADAPTER=None if MODEL_SPEC=='seedance' else _adapters.load(MODEL_SPEC)
class AdapterProvider:
 """Gives any adapter the same three calls the server already uses for Seedance."""
 def __init__(self,a):self.a=a
 def submit_video(self,native):return {'id':self.a.submit(native)}
 def get_task(self,tid):
  r=self.a.poll(tid);return {'status':r['status'],'content':{'video_url':r['video_url']},'error':r['error']}
 def download(self,url,dest):return self.a.download(url,dest)
if ADAPTER:provider=AdapterProvider(ADAPTER)
def native_body(body,record):
 """Turn the studio's internal request into the selected model's own body, after checking its limits."""
 imgs=[b for b in record['bindings'] if b.get('file') and b['role'] in ('first_frame','reference_image')]
 paths=[str(DATA/b['file']) for b in imgs]
 ff=[str(DATA/b['file']) for b in imgs if b['role']=='first_frame'];first=ff[0] if ff else None
 req=_vm.VideoRequest(prompt=body['content'][0]['text'],seconds=body['duration'],aspect_ratio=body['ratio'] if body['ratio']!='adaptive' else '16:9',
  resolution=body['resolution'],first_frame=first,reference_images=tuple(paths) if not first else (),
  reference_video=next((b['url'] for b in record['bindings'] if b.get('role')=='reference_video' and b.get('url')),None),audio=body.get('generate_audio',False),seed=body.get('seed'))
 pl=_vm.plan(req,ADAPTER.caps)
 if not pl.ok:raise ValueError('This model cannot run the shot as written: '+'; '.join(pl.problems))
 return ADAPTER.build(pl.request)
sys.path.insert(0,str(ROOT));
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def read():
 try:
  d=json.loads(PROJECT.read_text())
  if isinstance(d,dict) and isinstance(d.get('studies'),dict):
   for k in ('storyboard','motion'):d['studies'].setdefault(k,{'status':'not_recorded'})
  return d
 except FileNotFoundError:raise ValueError('Project file is missing: '+PROJECT.name)
 except json.JSONDecodeError as e:raise ValueError('Project file is corrupt: '+str(e))
def fps_of(p):
 try:return max(1,int(float(p.get('fps',24))))
 except (TypeError,ValueError):return 24
def draft_resolution():
 # Drafts use the cheapest resolution the active model offers (480p on Seedance).
 caps=ADAPTER.caps if ADAPTER else _adapters.PRESETS['seedance-2.5']
 if not caps.resolutions:return '480p'
 num=lambda r:int(''.join(c for c in str(r) if c.isdigit()) or 10**9)
 return min(caps.resolutions,key=num)
def ratio_of(p):
 # Nearest standard ratio to the project's width/height.
 try:a=float(p['width'])/float(p['height'])
 except (KeyError,TypeError,ValueError,ZeroDivisionError):return '16:9'
 std={'21:9':21/9,'16:9':16/9,'4:3':4/3,'1:1':1.0,'3:4':3/4,'9:16':9/16}
 return min(std,key=lambda k:abs(std[k]-a))
SHAPES={'16:9':(1920,1080),'9:16':(1080,1920),'1:1':(1080,1080),'4:3':(1440,1080),'21:9':(2560,1080)}
def out_size(p,preview):
 # Keep the project's own aspect ratio. The short side is 720 for a preview, else the chosen delivery quality (1080 or 2160).
 try:w=float(p.get('width'));h=float(p.get('height'));a=w/h if w>0 and h>0 else 16/9
 except (TypeError,ValueError):a=16/9
 try:short=720 if preview else int(p.get('final_short') or 2160)
 except (TypeError,ValueError):short=2160
 if a>=1:return int(round(short*a/2))*2,short
 return short,int(round(short/a/2))*2
def scratch(p):return not p.get('master')  # no existing film: shots are created here and the film is built from takes
def reflow(p):
 """Recompute frame positions after shots are added, removed, moved or the frame rate changes (only for projects with no master)."""
 f=fps_of(p);start=0
 for x in p['shots']:
  x['frames']=max(1,round(float(x.get('seconds',x['frames']/f))*f));x['start_frame']=start;start+=x['frames']
 p['duration_frames']=str(start)
def reapprove(p,chained_only=False):
 """Approvals of takes depend on timing, shape and neighbours; when those change, a human must look again."""
 for x in p['shots']:
  if not chained_only or x.get('chain_previous'):x['approved']=False
def recover(p):
 """After a restart: nothing can still be in flight in this process, so say honestly what is unknown."""
 n=0
 for sh in p.get('shots',[]):
  for t in sh.get('takes',[]):
   if t.get('status')=='submitting':
    t.update(status='submit_unknown',error='The server stopped before this submission was confirmed. The provider may have accepted and billed it: check its console, then resolve it here.');n+=1
 for e in p.get('exports',[]):
  if e.get('status')=='running':e.update(status='failed',error='Interrupted by a restart. Start the export again.',finished=stamp());n+=1
 return n
def ensure_dirs():
 for d in ('uploads','runs','exports','chain'):(DATA/d).mkdir(parents=True,exist_ok=True)
def write(p):
 tmp=PROJECT.with_name(PROJECT.name+'.'+uuid.uuid4().hex+'.tmp')
 try:
  with open(tmp,'w') as f:f.write(json.dumps(p,indent=2,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
  os.replace(tmp,PROJECT)
 finally:
  if tmp.exists():tmp.unlink()
def sha(path):
 h=hashlib.sha256()
 with open(path,'rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def shot(p,id):return next((s for s in p['shots'] if s['id']==id),None)
def local(rel):
 p=(DATA/rel).resolve()
 if not p.is_relative_to(DATA.resolve()):raise ValueError('Invalid file path')
 return p
def clip(s,t):return next((x for x in s['takes'] if x['id']==t),None)
def event(p,kind,detail):p['events'].append({'time':stamp(),'kind':kind,'detail':detail});p['events']=p['events'][-500:]
def known_image(p,asset):
 x=next((a for a in p['assets'] if a['id']==asset),None)
 if not x or x['kind']!='image':raise ValueError('Choose an uploaded image reference')
 return local(x['file'])
def chain_frame(p,s):
 """If the shot asks to chain, return the last frame of the previous shot's selected take; else None (the approved still is used)."""
 if not s.get('chain_previous'):return None
 i=p['shots'].index(s)
 if i==0:return None
 prev=p['shots'][i-1];t=clip(prev,prev.get('selected')) if prev.get('selected') not in (None,'original') else None
 if not t or t.get('status')!='succeeded' or not t.get('file'):return None
 src=local(t['file']);out=DATA/'chain'/f"{s['id']}-from-{prev['id']}-{t['id']}.png"
 if not out.is_file():_media.last_frame(src,out)
 return out
def active_model(p):
 caps=ADAPTER.caps if ADAPTER else _adapters.PRESETS['seedance-2.5']
 price=p.get('price') or {}
 secs=5;amt,txt=_craft.estimate_cost(caps.cost_unit,secs,price=price.get('per_second'),tokens_per_second=price.get('tokens_per_second'),tokens_price=price.get('per_token'))
 return {'spec':MODEL_SPEC,'name':caps.name,'cost_unit':caps.cost_unit,'estimate_5s':txt}
def payload(p,s,kind):
 if not s['board_approved']:raise ValueError('Approve the current storyboard frame before generating.')
 mode=kind if kind in ('story_baseline','story_control','motion_baseline','motion_control') else 'normal'
 if mode.startswith('motion_') and not s.get('motion_url'):raise ValueError('A public HTTPS motion video is required for both sides of a motion comparison.')
 motion=mode=='motion_control' or (mode=='normal' and bool(s.get('motion_url')))
 image=mode!='story_baseline'; refs=[]
 if image:
  if not s.get('board'):raise ValueError('Add a storyboard image to this shot first.')
  b=chain_frame(p,s) or local(s['board']);assert b.is_file();refs.append(('board',b))
  if mode not in ('story_baseline','story_control'):
   for id in s.get('reference_ids',[]):
    path=known_image(p,id);asset=next(a for a in p['assets'] if a['id']==id);refs.append((asset.get('role') or asset['name'],path))
 # Motion uses multi-reference mode; a first frame and reference_video cannot be mixed.
 omni=motion or mode.startswith('motion_') or len(refs)>1
 prompt=f"{p['style']}\nScene continuity: {s['continuity']}\nAction: {s['action']}\nCamera: {s['camera']}"
 if s.get('start_state'):prompt+='\nStarting state: '+s['start_state']
 if s.get('end_state'):prompt+='\nEnding state: '+s['end_state']
 if s.get('transition'):prompt+='\nTransition into next shot: '+s['transition']
 if s.get('feedback'):prompt+='\nReviewer feedback for the next take: '+s['feedback']
 if p.get('palette'):prompt+='\n'+_craft.palette_line(palette=(str(p['palette'])[:200],))
 if s.get('negative'):prompt+='\nKeep the frame: '+'; '.join(_craft.rewrite_negatives([str(x)[:120] for x in s['negative'][:8]]))+'.'
 if refs and omni:prompt='Use Image 1 for the shot composition. '+''.join(f'Use Image {i+2} for the approved reference {name}. ' for i,(name,_) in enumerate(refs[1:]))+prompt
 if motion:prompt+=' Use Video 1 for camera movement only, not its objects or appearance.'
 content=[{'type':'text','text':prompt}];bindings=[]
 for i,(name,path) in enumerate(refs):
  content.append({'type':'image_url','image_url':{'url':providers.data_url(path)},'role':'reference_image' if omni else 'first_frame'});bindings.append({'name':name,'file':str(path.relative_to(DATA)),'sha256':sha(path),'role':'reference_image' if omni else 'first_frame'})
 if motion:
  u=urllib.parse.urlparse(s['motion_url']);
  if u.scheme!='https' or not u.hostname or u.username or u.password:raise ValueError('Motion reference must be a public HTTPS video URL.')
  # Validate both sides of comparison use exactly the supplied asset; provider must be able to fetch it.
  req=urllib.request.Request(s['motion_url'],method='HEAD',headers={'User-Agent':'CreativeStudio/1.0'})
  with urllib.request.urlopen(req,timeout=15,context=providers.TLS) as response:
   if response.status!=200 or not response.headers.get_content_type().startswith('video/'):raise ValueError('Motion URL must return HTTP 200 and video Content-Type.')
  content.append({'type':'video_url','video_url':{'url':s['motion_url']},'role':'reference_video'});bindings.append({'name':'motion','url':s['motion_url'],'role':'reference_video'})
 duration=int(s.get('source_duration',5))
 if duration<4 or duration>30:raise ValueError('Draft source duration must be between 4 and 30 seconds; check model availability before submission.')
 if duration*fps_of(p)<s['frames']:raise ValueError('Draft duration is shorter than the selected edit segment.')
 body={'model':'dreamina-seedance-2-5-260628','content':content,'ratio':('adaptive' if refs and not omni and not ADAPTER else ratio_of(p)),'resolution':draft_resolution(),'duration':duration,'generate_audio':False,'draft':True,'seed':int(s.get('seed',15432))}
 if omni:body['omni_reference_task_type']='reference'
 # Audit includes exact prompt and reference hashes, but never base64, auth or secret.
 audit=copy.deepcopy(body)
 for c,b in zip([x for x in audit['content'] if x['type']=='image_url'],[x for x in bindings if 'file' in x]):c['image_url']['url']='file:'+b['file']+'#sha256='+b['sha256']
 return body,{'request':audit,'bindings':bindings,'mode':mode,'warnings':_craft.reference_warnings(MODEL_SPEC,[{'id':b.get('name',''),'role':b.get('role')} for b in bindings if b.get('file')])}
def submit(id,kind):
 with LOCK:
  p=read();s=shot(p,id)
  if not s:raise ValueError('Unknown shot')
  if any(t['status'] in ('submitting','submitted','running','queued','submit_unknown') for t in s['takes']):raise ValueError('A submission is pending or uncertain. Check it before submitting another.')
  body,record=payload(p,s,kind);native=native_body(body,record) if ADAPTER else None;rid=f"{id}-{int(time.time()*1000)}";run=DATA/'runs'/rid;run.mkdir(parents=True);(run/'request.json').write_text(json.dumps(record,indent=2)+'\n')
  take={'id':rid,'status':'submitting','mode':record['mode'],'created':stamp(),'request_file':str((run/'request.json').relative_to(DATA)),'prompt':body['content'][0]['text'],'seed':body['seed'],'resolution':body['resolution'],'decision':'pending','file':None,'task_id':None};s['takes'].append(take);event(p,'submit_started',rid);write(p)
 try:result=provider.submit_video(native if native is not None else body)
 except Exception as e:
  with LOCK:
   p=read();t=clip(shot(p,id),rid)
   if t['status']=='submitting':t.update(status=('failed' if getattr(e,'rejected',False) else 'submit_unknown'),error=str(e))
   event(p,'submission_failed' if t['status']=='failed' else 'submission_uncertain',rid);write(p)
  raise ValueError(('Provider rejected the request: ' if getattr(e,'rejected',False) else 'Submission outcome uncertain. Check the provider console before retrying: ')+str(e))
 with LOCK:
  p=read();t=clip(shot(p,id),rid);t.update(status='submitted',task_id=result['id']);event(p,'submitted',rid);write(p)
 return {'id':rid,'task_id':result['id']}
def poll(id,rid):
 with LOCK:
  p=read();s=shot(p,id);t=clip(s,rid) if s else None
  if not t or not t.get('task_id'):raise ValueError('No submitted task to check')
  if t['status']=='succeeded':return t
  taskid=t['task_id']
 result=provider.get_task(taskid);status=result.get('status','unknown');path=None
 if status=='succeeded':
  url=result.get('content',{}).get('video_url');
  if not url:raise ValueError('Provider returned no video URL.')
  path=DATA/'runs'/rid/'output.mp4';provider.download(url,path)
 with LOCK:
  p=read();t=clip(shot(p,id),rid);t.update(status=status,updated=stamp(),result={k:result.get(k) for k in ('model','resolution','duration','seed','usage','error')});
  if path:t.update(file=str(path.relative_to(DATA)),sha256=sha(path))
  event(p,'task_'+status,rid);write(p)
 return t
def approved(p):return all(s['board_approved'] and s['approved'] for s in p['shots'])
def export_work(eid,snapshot,preview=False):
 W,H=out_size(snapshot,preview)
 try:
  segs=snapshot['shots'];FPS=int(snapshot['fps']);TOTAL=sum(s['frames'] for s in segs)
  if not segs or FPS<1 or TOTAL<1:raise ValueError('The film needs at least one shot and a valid frame rate')
  if TOTAL!=int(snapshot.get('duration_frames',TOTAL)):raise ValueError('Shot lengths add up to %d frames but the film is set to %s'%(TOTAL,snapshot.get('duration_frames')))
  cmd=[FFMPEG,'-hide_banner','-v','error','-y','-filter_complex_threads','2'];f=[];sources=[]
  for i,s in enumerate(segs):
   t=clip(s,s['selected']) if s['selected']!='original' else None
   if not t and not snapshot.get('master'):raise ValueError('Shot %s has no take yet and this project has no master film. Generate and approve a take first.'%s['id'])
   path=local(t['file']) if t else Path(snapshot['master']);start=0 if t else s['start_frame']/FPS
   if t and (t.get('status')!='succeeded' or sha(path)!=t.get('sha256')):raise ValueError('Approved shot changed or is missing: '+s['id'])
   if t:
    dur=float(subprocess.check_output([FFPROBE,'-v','error','-show_entries','format=duration','-of','csv=p=0',str(path)]).decode().strip() or 0)
    if dur*FPS<s['frames']-0.5:raise ValueError('The take for shot %s is %.1fs but the shot is %.1fs. Generate a longer take or shorten the shot.'%(s['id'],dur,s['frames']/FPS))
   sources.append({'shot':s['id'],'source':str(path),'sha256':sha(path),'selected':s['selected']});cmd+=['-i',str(path)]
   f.append(f'[{i}:v]fps={FPS},trim=start_frame={round(start*FPS)}:end_frame={round(start*FPS)+s["frames"]},setpts=PTS-STARTPTS,scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},setsar=1,format=yuv420p[v{i}]')
  # Soundtrack: an uploaded audio file wins, else the master film's own audio, else a silent track (clearly recorded as such).
  if snapshot.get('audio'):asrc='asset';cmd+=['-i',str(local(snapshot['audio']['file']))]
  elif snapshot.get('master'):asrc='master';cmd+=['-i',snapshot['master']]
  else:asrc='silent';cmd+=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
  f.append(f'[{len(segs)}:a]apad,atrim=duration={TOTAL/FPS},asetpts=PTS-STARTPTS[a]');logo=snapshot.get('logo')
  if logo:lp=local(logo['file']);cmd+=['-i',str(lp)];f.append(''.join(f'[v{i}]' for i in range(len(segs)))+f'concat=n={len(segs)}:v=1:a=0[vc]');f.append(_craft.logo_filter(logo.get('position','bottom-right'),logo.get('width',240)).replace('[1:v]',f'[{len(segs)+1}:v]').replace('[0:v]','[vc]')+'[v]')
  else:f.append(''.join(f'[v{i}]' for i in range(len(segs)))+f'concat=n={len(segs)}:v=1:a=0[v]')
  out=DATA/'exports'/(eid+'.mp4');cmd+=['-filter_complex',';'.join(f),'-map','[v]','-map','[a]','-t',str(TOTAL/FPS),'-r',str(FPS),'-c:v','libx264','-preset','veryfast','-crf','23' if preview else '19','-c:a','aac','-b:a','192k','-movflags','+faststart',str(out)];subprocess.run(cmd,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
  z=json.loads(subprocess.check_output([FFPROBE,'-v','error','-show_entries','stream=codec_type,width,height,r_frame_rate,nb_frames:format=duration','-of','json',str(out)]));v=next(x for x in z['streams'] if x['codec_type']=='video')
  if v.get('width')!=W or v.get('height')!=H or v.get('r_frame_rate')!=f'{FPS}/1' or int(v.get('nb_frames',0))!=TOTAL or abs(float(z['format']['duration'])-TOTAL/FPS)>.001 or not any(x['codec_type']=='audio' for x in z['streams']):raise ValueError('Export failed format or audio-stream check')
  a=subprocess.run([FFMPEG,'-hide_banner','-i',str(out),'-af','volumedetect','-f','null','-'],capture_output=True,text=True,check=True).stderr;m=re.search(r'max_volume:\s*(-?[0-9.]+) dB',a)
  if asrc!='silent' and (not m or float(m.group(1))<=-50):raise ValueError('Export audio is silent or could not be checked')
  result={'preview':preview,'status':'succeeded','file':str(out.relative_to(DATA)),'sha256':sha(out),'sources':sources,'probe':z,'audio_source':asrc,'max_volume_db':float(m.group(1)) if m else None,'finished':stamp()}
 except subprocess.CalledProcessError as e:
  tail=(e.stderr.decode(errors='replace') if isinstance(e.stderr,bytes) else (e.stderr or '')).strip().splitlines()
  result={'status':'failed','error':'ffmpeg stopped (exit %s): %s'%(e.returncode,tail[-1][:160] if tail else 'no message; the job was probably killed or interrupted'),'finished':stamp()}
 except Exception as e:result={'status':'failed','error':str(e)[:300],'finished':stamp()}
 with LOCK:
  p=read();item=next(x for x in p['exports'] if x['id']==eid);item.update(result);event(p,'export_'+result['status'],eid);write(p)
def export_safe(eid,snapshot,preview):
 try:export_work(eid,snapshot,preview)
 except Exception as e:
  try:
   with LOCK:
    p=read();item=next((x for x in p['exports'] if x['id']==eid),None)
    if item:item.update(status='failed',error=str(e)[:300],finished=stamp());write(p)
  except Exception:pass
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def reply(self,status,obj):
  data=json.dumps(obj,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data)
 def body(self):
  try:n=int(self.headers.get('Content-Length','0'))
  except ValueError:raise ValueError('Invalid Content-Length')
  if n<0:raise ValueError('Invalid Content-Length')
  if n>30*1024*1024:raise ValueError('File is too large (30 MB maximum).')
  try:d=json.loads(self.rfile.read(n) or b'{}')
  except (ValueError,UnicodeDecodeError):raise ValueError('Request body must be valid JSON')
  if not isinstance(d,dict):raise ValueError('Request body must be a JSON object')
  return d
 def host_ok(self):
  h=(self.headers.get('Host') or '').rsplit(':',1)[0].strip('[]')
  return h in ('127.0.0.1','localhost','::1','')
 def do_GET(self):
  try:
   if not self.host_ok():raise ValueError('Local access only')
   route=urllib.parse.urlsplit(self.path).path
   if route=='/api/project':
    p=read();p['active_model']=active_model(p);p['export_size']={'preview':out_size(p,True),'final':out_size(p,False)};p['key_configured']=bool(os.getenv('ARK_API_KEY') or (ROOT.parents[1]/'.env').is_file());self.reply(200,p);return
   if route=='/media/master':
    mp=read().get('master')
    if not mp:self.reply(404,{'error':'This project has no master film.'});return
    path=Path(mp)
   elif route.startswith('/media/'):path=local(urllib.parse.unquote(route[7:]))
   else:
    path=(ROOT/'static'/('index.html' if route=='/' else route.lstrip('/'))).resolve()
    if not path.is_relative_to((ROOT/'static').resolve()):raise ValueError('Invalid path')
   if not path.is_file():self.send_error(404);return
   size=path.stat().st_size;mime=mimetypes.guess_type(path.name)[0] or 'application/octet-stream';start=0;end=size-1;header=self.headers.get('Range');partial=False
   if header:
    m=re.fullmatch(r'bytes=(\d*)-(\d*)',header.strip())
    if not m: self.send_error(416);return
    if m.group(1):start=int(m.group(1));end=min(end,int(m.group(2))) if m.group(2) else end
    else:start=max(0,size-int(m.group(2)))
    if start> end:self.send_error(416);return
    partial=True
   self.send_response(206 if partial else 200);self.send_header('Content-Type',mime);self.send_header('Accept-Ranges','bytes');self.send_header('Content-Length',str(end-start+1));
   if partial:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
   self.end_headers()
   with path.open('rb') as f:
    f.seek(start);left=end-start+1
    while left:
     b=f.read(min(left,256*1024));
     if not b:break
     self.wfile.write(b);left-=len(b)
  except (BrokenPipeError,ConnectionResetError):pass
  except Exception as e:self.reply(400,{'error':str(e)})
 def do_POST(self):
  try:
   if not self.host_ok():raise ValueError('Local access only')
   if self.headers.get('Origin') and urllib.parse.urlparse(self.headers['Origin']).hostname not in ('127.0.0.1','localhost'):raise ValueError('Local access only')
   route=urllib.parse.urlsplit(self.path).path;d=self.body();parts=route.strip('/').split('/')
   if len(parts)>=4 and parts[:2]==['api','shots'] and parts[3]=='submit':self.reply(200,submit(parts[2],d.get('mode','normal')));return
   if len(parts)==5 and parts[:2]==['api','shots'] and parts[3]=='poll':self.reply(200,poll(parts[2],parts[4]));return
   with LOCK:
    p=read()
    if route=='/api/brief':
     changed=any(k in d and str(d[k])[:3000]!=p.get(k,'') for k in ('brand','product','idea','style'))
     for k in ('title','brand','product','idea','style'):
      if k in d:p[k]=str(d[k])[:3000]
     if 'palette' in d:p['palette']=str(d['palette'])[:200]
     if d.get('shape'):
      if d['shape'] not in SHAPES:raise ValueError('Shape must be one of: '+', '.join(SHAPES))
      new=tuple(str(v) for v in SHAPES[d['shape']])
      if (p.get('width'),p.get('height'))!=new:
       if not scratch(p):raise ValueError('The film shape is fixed by the master film.')
       p['width'],p['height']=new;reapprove(p)
     if d.get('quality'):
      if d['quality'] not in ('1080p','4k'):raise ValueError('Quality must be 1080p or 4k')
      p['final_short']=1080 if d['quality']=='1080p' else 2160
     if d.get('fps'):
      try:nf=int(d['fps'])
      except (TypeError,ValueError):raise ValueError('Frame rate must be 24, 25 or 30')
      if nf not in (24,25,30):raise ValueError('Frame rate must be 24, 25 or 30')
      if nf!=fps_of(p):
       if not scratch(p):raise ValueError('The frame rate is fixed by the master film.')
       p['fps']=str(nf);reflow(p);reapprove(p)
     if 'audio' in d:
      if d['audio']:
       a=next((x for x in p['assets'] if x['id']==d['audio']),None)
       if not a or a['kind']!='audio':raise ValueError('Choose an uploaded audio file for the soundtrack')
       p['audio']={'file':a['file'],'name':a['name']}
      else:p.pop('audio',None)
     if 'price' in d:
      pr=d['price'];ok=isinstance(pr,dict) and all(k in('per_second','tokens_per_second','per_token') and isinstance(v,(int,float)) and v>=0 for k,v in pr.items())
      if not ok:raise ValueError('Prices must be non-negative numbers: per_second, tokens_per_second, per_token')
      p['price']=pr
     if 'logo' in d:
      lg=d['logo']
      if lg:
       a=next((x for x in p['assets'] if x['id']==lg.get('asset')),None)
       if not a:raise ValueError('Choose an uploaded image for the logo')
       _craft.logo_filter(lg.get('position','bottom-right'),lg.get('width',240))
       p['logo']={'file':a['file'],'position':lg.get('position','bottom-right'),'width':int(lg.get('width',240))}
      else:p.pop('logo',None)
     if changed:
      for s in p['shots']:s['board_approved']=False;s['approved']=False
     event(p,'brief_updated','Creative brief updated; shot approvals reset' if changed else 'Creative brief updated')
    elif route=='/api/shots':
     if not scratch(p):raise ValueError('This project is built from a master film, so its shots follow that film. Start a new project to add shots.')
     if len(p['shots'])>=60:raise ValueError('At most 60 shots per project.')
     try:secs=int(d.get('seconds',5))
     except (TypeError,ValueError):raise ValueError('Seconds must be a whole number from 1 to 30.')
     if not 1<=secs<=30:raise ValueError('Seconds must be a whole number from 1 to 30.')
     title=str(d.get('title','')).strip()[:120] or 'Shot %d'%(len(p['shots'])+1)
     n=1+max([int(re.sub(r'\D','',x['id']) or 0) for x in p['shots']]+[0]);sid='S%02d'%n
     board=''
     if d.get('board_asset'):board=str(known_image(p,d['board_asset']).relative_to(DATA))
     p['shots'].append({'id':sid,'title':title,'seconds':secs,'frames':secs*fps_of(p),'start_frame':0,'action':str(d.get('action',''))[:3000],'camera':str(d.get('camera',''))[:3000],'continuity':'','board':board,'board_approved':False,'approved':False,'selected':'original','takes':[],'reference_ids':[],'source_duration':max(4,secs),'start_state':'','end_state':'','transition':'','motion_url':'','feedback':''})
     reflow(p);event(p,'shot_added',sid)
    elif route=='/api/upload':
     name=Path(str(d.get('name','file'))).name;ext=Path(name).suffix.lower();kind='image' if ext in ('.png','.jpg','.jpeg','.webp') else ('video' if ext in ('.mp4','.mov') else ('audio' if ext in ('.wav','.mp3','.m4a') else None))
     if not kind:raise ValueError('Upload PNG, JPG, WebP, MP4, MOV, WAV, MP3 or M4A.')
     raw=base64.b64decode(d.get('data',''),validate=True)
     if not raw or len(raw)>20*1024*1024:raise ValueError('File must be non-empty and at most 20 MB.')
     # Validate actual content, not only the filename.
     if kind=='image':
      from PIL import Image
      import io
      im=Image.open(io.BytesIO(raw));im.verify()
     ensure_dirs();fid=f"a{int(time.time()*1000)}{uuid.uuid4().hex[:6]}";dest=DATA/'uploads'/(fid+ext);dest.write_bytes(raw);p['assets'].append({'id':fid,'name':name,'file':str(dest.relative_to(DATA)),'kind':kind,'sha256':sha(dest),'role':str(d.get('role','reference'))[:100]});event(p,'asset_uploaded',name)
    elif len(parts)==4 and parts[:2]==['api','shots']:
     s=shot(p,parts[2]);action=parts[3]
     if not s:raise ValueError('Unknown shot')
     if action=='edit':
      for k in ('action','camera','continuity','motion_url','feedback','start_state','end_state','transition'):
       if k in d:s[k]=str(d[k])[:3000]
      if 'chain_previous' in d:s['chain_previous']=bool(d['chain_previous'])
      if 'negative' in d:
       if not isinstance(d['negative'],list) or len(d['negative'])>8:raise ValueError('Give up to eight constraints')
       s['negative']=[str(x)[:120] for x in d['negative']]
      if 'seconds' in d:
       if not scratch(p):raise ValueError('Shot length follows the master film.')
       sec=int(d['seconds'])
       if not 1<=sec<=30:raise ValueError('Seconds must be 1 to 30.')
       s['seconds']=sec;s['approved']=False;s['source_duration']=max(int(s.get('source_duration',5)),4,sec);reflow(p)
       if 'source_duration' in d:d['source_duration']=max(int(d['source_duration']),s['source_duration'])
      if 'source_duration' in d:
       duration=int(d['source_duration'])
       if duration<4 or duration>30 or duration*fps_of(p)<s['frames']:raise ValueError('Invalid source duration for this shot')
       s['source_duration']=duration
      if 'reference_ids' in d:
       if not isinstance(d['reference_ids'],list) or len(d['reference_ids'])>4:raise ValueError('Choose at most four references')
       for id in d['reference_ids']:known_image(p,id)
       s['reference_ids']=d['reference_ids']
      if 'board_asset' in d and d['board_asset']:
       src=known_image(p,d['board_asset']);s['board']=str(src.relative_to(DATA))
      s['board_approved']=False;s['approved']=False;event(p,'shot_edited',s['id'])
     elif action=='board':
      if not d.get('note','').strip():raise ValueError('Add a short storyboard review note.')
      if not s.get('board'):raise ValueError('Add a storyboard image to this shot first.')
      s['board_approved']=True;s['board_review']={'note':d['note'][:1000],'time':stamp()};event(p,'board_approved',s['id'])
     elif action=='review':
      decision=d.get('decision');rid=d.get('take','original');note=d.get('note','').strip()
      if decision not in ('approve','reject') or not note:raise ValueError('Choose a decision and add review feedback.')
      if not s['board_approved']:raise ValueError('Approve the storyboard for this shot first.')
      if rid!='original':
       t=clip(s,rid)
       if not t or t['status']!='succeeded':raise ValueError('Select a completed take to review.')
       t.update(decision=decision,review={'note':note[:1000],'time':stamp()})
      if decision=='approve':s.update(selected=rid,approved=True,review={'note':note[:1000],'time':stamp(),'take':rid})
      else:
       if s['selected']==rid:s['approved']=False
       s['feedback']=note[:1000]
      event(p,'shot_'+decision,s['id']+' '+rid)
     elif action in ('delete','move'):
      if not scratch(p):raise ValueError('Shots of a master-film project cannot be removed or reordered.')
      i=p['shots'].index(s)
      if action=='delete':
       if s['takes']:raise ValueError('This shot already has takes. Keep it, or start a new project.')
       p['shots'].pop(i);event(p,'shot_deleted',s['id'])
      else:
       j=i+(-1 if d.get('direction')=='earlier' else 1)
       if not 0<=j<len(p['shots']):raise ValueError('Already at the end.')
       p['shots'][i],p['shots'][j]=p['shots'][j],p['shots'][i];event(p,'shot_moved',s['id'])
      reflow(p);reapprove(p,chained_only=True)
     elif action=='resolve':
      t=clip(s,d.get('take'))
      if not t or t['status']!='submit_unknown':raise ValueError('Only an uncertain submission can be resolved.')
      if d.get('outcome')=='not_billed':
       t.update(status='abandoned',resolved={'outcome':'user confirmed nothing was billed','time':stamp()});event(p,'submission_resolved',t['id']+' not billed')
      elif d.get('outcome')=='attach':
       tid=str(d.get('task_id','')).strip()
       if not re.fullmatch(r'[\w.:-]{3,200}',tid):raise ValueError('Paste the task id exactly as the provider shows it.')
       if any(x.get('task_id')==tid for sh in p['shots'] for x in sh['takes']):raise ValueError('That task id is already attached to a take.')
       t.update(status='submitted',task_id=tid,resolved={'outcome':'user attached task id','time':stamp()});event(p,'submission_resolved',t['id']+' task id attached')
      else:raise ValueError('Choose not_billed or attach.')
     elif action=='revoke':
      s['approved']=False
      if d.get('level')=='board':s['board_approved']=False
      event(p,'approval_revoked',s['id']+' '+str(d.get('level','shot')))
     else:raise ValueError('Unknown shot action')
    elif route=='/api/study':
     kind=d.get('kind');sid=d.get('shot');s=shot(p,sid)
     if kind not in ('storyboard','motion') or not s:raise ValueError('Choose a study and shot.')
     a=clip(s,d.get('baseline'));b=clip(s,d.get('controlled'));wanted=('story_baseline','story_control') if kind=='storyboard' else ('motion_baseline','motion_control')
     if not a or not b or (a['mode'],b['mode'])!=wanted or a['status']!='succeeded' or b['status']!='succeeded':raise ValueError('Select a completed matched baseline and control from this shot.')
     # Compare request metadata rather than assuming a successful generation proves an improvement.
     ra=json.loads(local(a['request_file']).read_text());rb=json.loads(local(b['request_file']).read_text());
     if a['seed']!=b['seed'] or a['prompt'].replace('Use Image 1 for the shot composition. ','').replace(' Use Video 1 for camera movement only, not its objects or appearance.','')!=b['prompt'].replace('Use Image 1 for the shot composition. ','').replace(' Use Video 1 for camera movement only, not its objects or appearance.',''):raise ValueError('Prompts or seeds differ; regenerate a matched pair.')
     ar,br=ra['request'],rb['request']
     if any(ar.get(k)!=br.get(k) for k in ('model','ratio','resolution','duration','generate_audio','draft','seed')):raise ValueError('Request settings differ; regenerate a matched pair.')
     ai=[x for x in ra['bindings'] if 'file' in x];bi=[x for x in rb['bindings'] if 'file' in x]
     if kind=='storyboard' and (ai or len(bi)!=1 or bi[0]['name']!='board'):raise ValueError('Storyboard comparison requires text-only baseline and one storyboard reference.')
     if kind=='motion' and ([(x['name'],x['sha256']) for x in ai]!=[(x['name'],x['sha256']) for x in bi] or any(x.get('name')=='motion' for x in ra['bindings']) or not any(x.get('name')=='motion' for x in rb['bindings'])):raise ValueError('Motion comparison must use identical image references and differ only in motion video.')
     if not d.get('constraint','').strip() or not d.get('observation','').strip():raise ValueError('Add the intended constraint and what actually happened.')
     p['studies'][kind]={'status':'recorded','shot':sid,'baseline':a['id'],'controlled':b['id'],'constraint':d['constraint'][:1000],'observation':d['observation'][:2000],'time':stamp(),'note':'Human observations; not proof of repeatability.'};event(p,'study_recorded',kind+' '+sid)
    elif route=='/api/export':
     preview=bool(d.get('preview'))
     if not preview and not approved(p):raise ValueError('Approve every storyboard and selected shot before export.')
     if any(x['status']=='running' for x in p['exports']):raise ValueError('An export is already running.')
     eid=('preview-' if preview else 'film-')+str(int(time.time()*1000));p['exports'].append({'id':eid,'status':'running','created':stamp(),'preview':preview});event(p,'export_started',eid);write(p);threading.Thread(target=export_safe,args=(eid,copy.deepcopy(p),preview),daemon=True).start();self.reply(200,{'id':eid});return
    else:raise ValueError('Unknown operation')
    write(p)
   self.reply(200,{'ok':True})
  except Exception as e:self.reply(400,{'error':str(e)})
if __name__=='__main__':
 import argparse
 a=argparse.ArgumentParser();a.add_argument('--port',type=int,default=8765);o=a.parse_args();ensure_dirs()
 import fcntl
 lock=open(DATA/'.studio.lock','w')
 try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except OSError:sys.exit('Another studio is already using this data folder. Close it first.')
 if not PROJECT.exists():shutil.copy(ROOT/'project.example.json',PROJECT);print('Started a new empty project.',flush=True)
 with LOCK:
  try:
   p=read();n=recover(p)
   if n:event(p,'recovered',f'{n} item(s) were left unfinished by a restart');write(p);print(f'Recovered {n} unfinished item(s) from the last run.',flush=True)
  except ValueError as e:print('Warning:',e,flush=True)
 server=ThreadingHTTPServer(('127.0.0.1',o.port),Handler);print(f'Open http://127.0.0.1:{o.port}',flush=True);server.serve_forever()
