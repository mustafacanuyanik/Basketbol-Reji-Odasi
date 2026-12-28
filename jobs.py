"""Ortak proje ve kayıt noktaları. Arayüz ağır görüntü kitaplıklarını yüklemez."""
from pathlib import Path
from fractions import Fraction
import os,sys,ctypes,json,hashlib,subprocess as sp,msvcrt,time,datetime as dt
import shutil
FROZEN=getattr(sys,'frozen',False)
BASE=Path(sys.executable if FROZEN else __file__).resolve().parent
OUT=BASE/'outputs'
OUT.mkdir(exist_ok=True)
VERSION='1.2.3'
W=BASE/'work'/'full'
W.mkdir(parents=True,exist_ok=True)
CFG=BASE/'proje.json'
STATE=W/'durum.json'
FLAG=W/'pause'
POWER=W/'uyku_serbest'
STATUS=OUT/'Islem_Durumu.txt'
SIZES={'4K':(3840,2160,85),'2K':(2560,1440,42),'FHD':(1920,1080,24)}
CPU={'Medium':(3,2,2,3),'High':(5,3,4,5),'Highest':(8,5,6,9)}
GPU={'Medium':(1,10),'High':(3,25),'Highest':(6,0)}
STEP=600
PY=Path(sys.executable).with_name('python.exe')
if FROZEN:
    PY=BASE/'.venv'/'Scripts'/'python.exe'
    if not PY.is_file():PY=Path(shutil.which('python.exe') or 'python.exe')
HIDE=sp.CREATE_NO_WINDOW
def load(p,default=None):
    try:return json.loads(p.read_text(encoding='utf-8-sig'))
    except (OSError,ValueError):return default
def save(p,data):
    tmp=p.with_name(p.name+f'.{os.getpid()}.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=1),encoding='utf8')
    for i in range(12):
        try:tmp.replace(p);return
        except PermissionError:time.sleep(.03)
    tmp.replace(p)
def lock():
    f=(W/'run.lock').open('ab+')
    f.seek(0)
    try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:f.close();return None
    return f
def busy():
    f=lock()
    if f is None:return True
    f.close();return False
def key(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()[:16]
def stamp(path):
    path=Path(path).resolve()
    st=path.stat()
    return [str(path),st.st_size,st.st_mtime_ns]
def probe(path):
    return json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-show_format',
        '-show_data_hash','sha256','-of','json',str(path)],creationflags=HIDE,stderr=sp.PIPE))
def meta(path):
    info=probe(path)
    v=next((a for a in info['streams'] if a['codec_type']=='video' and not a.get('disposition',{}).get('attached_pic')),None)
    if not v:raise ValueError(f'Video akışı yok. {path}')
    rate=v['avg_frame_rate'] if v['avg_frame_rate']!='0/0' else v['r_frame_rate']
    fps=float(Fraction(rate))
    if not 1<=fps<=120:raise ValueError(f'Kare hızı okunamadı. {path}')
    dur=float(v.get('duration') or info['format']['duration'])
    n=int(v.get('nb_frames') or round(fps*dur))
    if n<2:raise ValueError('Video çok kısa.')
    sig=stamp(path)
    old=load(BASE/'sources.json',[])
    orig=next((str(i+1) for i,row in enumerate(old) if row[1:]==sig[1:] and Path(row[0])==Path(sig[0])),None)
    return dict(path=sig[0],stamp=sig,id=orig or key(sig),fps=fps,rate=rate,n=n,seconds=dur,
        w=v['width'],h=v['height'],audio=any(s['codec_type']=='audio' for s in info['streams']),
        codec=v['codec_name'],extra=v.get('extradata_hash'),pix=v.get('pix_fmt'),timescale=v.get('time_base'),
        rotate=any(s.get('rotation',0)%360 for s in v.get('side_data_list',[])),nominal=v['r_frame_rate'])
def config():
    if CFG.exists():
        c=load(CFG)
        if not c:raise ValueError('proje.json okunamadı.')
        return c
    clips=[meta(s[0]) for s in load(BASE/'sources.json',[])]
    c=dict(zoom=2.,size='4K',cpu='High',gpu='High',sleep=True,engine='Otomatik',analysis=clips,join=clips.copy())
    save(CFG,c);return c
def validate(c):
    if not c['analysis'] and not c['join']:raise ValueError('En az bir video seçin.')
    if len(c['join'])==1:raise ValueError('Birleştirmek için ikinci dosyayı ekleyin veya birleştirme listesini temizleyin.')
    if c['zoom'] not in [1.5,2.,2.5] or c['size'] not in SIZES:raise ValueError('Görüntü ayarlarını kontrol edin.')
    for group in ['analysis','join']:
        if len({a['id'] for a in c[group]})!=len(c[group]):raise ValueError('Aynı listede yinelenen dosya var.')
        for a in c[group]:
            if stamp(a['path'])!=a['stamp']:raise ValueError('Kaynak değişmiş. Listeden çıkarıp yeniden ekleyin.\n'+a['path'])
            if group=='analysis' and (a['w']*9!=a['h']*16 or a['w']%2 or a['h']%2 or a['rotate'] or
                 abs(float(Fraction(a['nominal']))-a['fps'])>.01 or abs(a['seconds']*a['fps']-a['n'])>1):
                raise ValueError('Otomatik zoom için sabit kare hızlı, yatay 16:9 video seçin.\n'+a['path'])
def track(a):
    return W/f"track{a['id']}.jsonl"
def folder(c,a):
    return W/('video_'+key([a['id'],c['zoom'],c['size'],c['engine'],'v2']))
def output(c,a):
    return OUT/(Path(a['path']).stem+'_'+c['size']+'_x'+('%g'%c['zoom'])+'_'+folder(c,a).name[-6:]+'.mp4')
def merged(c):
    chosen={a['id'] for a in c['analysis']}
    tag=key([c['size'],c['engine'],[(a['id'],c['zoom'] if a['id'] in chosen else 0) for a in c['join']]])
    return OUT/('Basketbol_Birlesik_'+c['size']+'_'+tag[:8]+'.mp4')
def result(c):
    return merged(c) if c['join'] else output(c,c['analysis'][-1])
def jobid(c):
    return key([[a['id'] for a in c['analysis']],[a['id'] for a in c['join']],c['size'],c['zoom'],c['engine']])
def lines(p):
    if not p.exists():return 0
    with p.open('rb') as f:return sum(b.count(b'\n') for b in iter(lambda:f.read(1048576),b''))
def progress(c):
    items=c['analysis']
    steps=[a['n'] if track(a).exists() else min(a['n'],lines(track(a).with_suffix('.tmp'))) for a in items]
    renders=[]
    for a in items:
        n=a['n']
        renders.append(n if output(c,a).is_file() else sum(min(STEP,n-k) for k in range(0,n,STEP)
                         if (folder(c,a)/f'v{k:07d}.mp4').exists()))
    return dict(job=jobid(c),analysis=steps,render=renders,join=int(bool(c['join'] and merged(c).exists())),
                phase='idle',fps=0,at=time.time(),name='',error='')
def finished(c):
    return bool(c['analysis'] or c['join']) and all(output(c,a).exists() for a in c['analysis']) and (not c['join'] or merged(c).exists())
def ratekey(c,stage):
    return key([stage,c['cpu']]+([] if stage=='analysis' else [c['gpu'],c['engine'],c['size']]))
def estimate(c,s):
    rates=load(W/'rates.json',{})
    n=sum(a['n'] for a in c['analysis'])
    a=max(0,n-sum(s['analysis']));r=max(0,n-sum(s['render']))
    # İlk etap için bu bilgisayardaki önceki ölçümler, sonra gerçek hızlar.
    ta=rates.get(ratekey(c,'analysis'),{'Medium':8,'High':12.54,'Highest':16}[c['cpu']])
    tr=rates.get(ratekey(c,'render'),{'4K':5,'2K':9,'FHD':14}[c['size']])
    if s.get('fps',0)>0 and s['phase']=='analysis':ta=s['fps']
    if s.get('fps',0)>0 and s['phase']=='render':tr=s['fps']
    remaining=a/max(.01,ta)+r/max(.01,tr)
    pending=sum(t['seconds'] for t in c['analysis'] if not output(c,t).exists())
    remaining+=pending/22
    if c['join'] and not s['join']:
        duration=sum(t['seconds'] for t in c['join'])
        nominal=duration/22 if s.get('copy',all(x in c['analysis'] for x in c['join'])) else duration*30/tr
        if s.get('phase')=='join' and s.get('join_speed',0)>0:nominal=duration/s['join_speed']
        remaining+=nominal*(1-s['join'])
    return remaining,bool((a and ratekey(c,'analysis') not in rates) or (r and ratekey(c,'render') not in rates) or (c['join'] and not s['join']))
def duration(secs):
    h,rem=divmod(max(0,round(secs)),3600);m,s=divmod(rem,60)
    return f'{h:02d}:{m:02d}:{s:02d}'
def report(c,s):
    n=sum(a['n'] for a in c['analysis'])
    secs,_=estimate(c,s)
    text=[dt.datetime.now().strftime('%d.%m.%Y %H:%M:%S'),f"{c['size']}  •  {c['zoom']:g}×  •  CPU {c['cpu']}  •  GPU {c['gpu']}"]
    for k,nm in [('analysis','Takip'),('render','Kodlama')]:
        if n:text.append(f'\n{nm}   %{100*sum(s[k])/n:.1f}')
        text += [f"   {Path(t['path']).name}   {v} / {t['n']}" for t,v in zip(c['analysis'],s[k])]
    if c['join']:text.append(f"\nBirleştirme   %{100*s['join']:.1f}")
    if s['phase']=='done':text.append('Tamamlandı.')
    elif s['phase']=='paused':
        text.append('Duraklatıldı.')
        if secs:
            text+=['Tahmini kalan süre  '+duration(secs),'Bu güncelleme anında başlatılırsa tahmini bitiş  '+dt.datetime.fromtimestamp(time.time()+secs).strftime('%d.%m.%Y %H:%M')]
    elif s['error']:text.append(s['error'])
    else:text+=['Tahmini kalan süre  '+duration(secs),'Tahmini bitiş  '+dt.datetime.fromtimestamp(time.time()+secs).strftime('%d.%m.%Y %H:%M')]
    try:STATUS.write_text('\n'.join(text),encoding='utf-8-sig')
    except OSError:pass
def start(c):
    if busy():return
    validate(c)
    save(CFG,c)
    FLAG.unlink(missing_ok=True)
    with (W/'v2.log').open('ab') as log:
        sp.Popen([str(PY),'-B','-u',str(BASE/'engine.py')],cwd=BASE,stdout=log,stderr=log,
                 creationflags=HIDE|sp.CREATE_NEW_PROCESS_GROUP,env=dict(os.environ,PYTHONIOENCODING='utf-8'))
