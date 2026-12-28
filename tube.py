"""YouTube yüklemeleri ayrı bir Windows işleminde çalışır."""
from pathlib import Path
import ctypes as ct
from ctypes import wintypes as wt
import json, os, re, sys, time, secrets, subprocess as sp, msvcrt
from urllib.parse import urlsplit
import jobs as j

ROOT = Path(os.environ["LOCALAPPDATA"]) / "Basketbol4K" / "community-v1"
AUTH = ROOT / "youtube.bin"
STATUS = j.W / 'community-youtube.json'
STOP = j.W / "youtube.pause"
SCOPE = "https://www.googleapis.com/auth/youtube.upload"
API = "https://youtube.googleapis.com/upload/youtube/v3/videos"
CHUNK = 8 * 1024 * 1024
PRIVACY = {"Gizli":"private","Liste dışı":"unlisted","Herkese açık":"public"}

class UploadError(Exception):
    pass

class Blob(ct.Structure):
    _fields_ = [("size",wt.DWORD),("ptr",ct.c_void_p)]

def protect(raw, decrypt=False):
    buf=ct.create_string_buffer(raw)
    src=Blob(len(raw),ct.addressof(buf))
    dst=Blob()
    fn=ct.windll.crypt32.CryptUnprotectData if decrypt else ct.windll.crypt32.CryptProtectData
    if not fn(ct.byref(src),None,None,None,None,1,ct.byref(dst)):
        raise UploadError("Yerel anahtar Windows hesabıyla açılamadı.")
    try:return ct.string_at(dst.ptr,dst.size)
    finally:ct.windll.kernel32.LocalFree(ct.c_void_p(dst.ptr))

def store(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix('.'+secrets.token_hex(6))
    tmp.write_bytes(protect(json.dumps(obj).encode()))
    tmp.replace(p)

def read(p):
    return json.loads(protect(p.read_bytes(),True))

def deps():
    if (j.BASE/'.deps').exists():sys.path.insert(0,str(j.BASE/'.deps'))

def client_settings(data):
    if isinstance(data,dict):
        cid=data.get('client_id')
        secret=data.get('client_secret')
        if (isinstance(cid,str) and re.fullmatch(r'[A-Za-z0-9_-]+[.]apps[.]googleusercontent[.]com',cid)
                and isinstance(secret,str) and secret.strip()):
            return dict(client_id=cid,client_secret=secret)
    raise UploadError("Google Cloud’da Masaüstü uygulaması türüyle oluşturulan istemciyi seçin.")

def desktop_file(path):
    try:
        data=json.loads(Path(path).read_text(encoding='utf-8-sig'))
        return client_settings(data['installed'])
    except (OSError,ValueError,KeyError,TypeError):
        raise UploadError("Masaüstü istemci dosyası okunamadı.") from None

def configure(path):
    config=desktop_file(path)
    store(ROOT/'desktop.bin',config)

def desktop_client():
    local=ROOT/'desktop.bin'
    if local.exists():return client_settings(read(local))
    if AUTH.exists():return client_settings(read(AUTH)['credentials'])

    raise UploadError("Bu kurulumda Google bağlantısı henüz yapılandırılmadı. Kendi Google masaüstü OAuth JSON dosyanızı seçin.")

def configured():
    return (ROOT/'desktop.bin').is_file()

def renew_soon():
    if not AUTH.exists():return False
    try:return time.time()-read(AUTH).get('granted',0)>6*86400
    except Exception:return True

def pending_sessions():
    return any(not read(p).get('id') for p in ROOT.glob('session-*.bin'))

def connect():
    if j.FROZEN:
        task=sp.run([str(j.PY),'-B',str(j.BASE/'tube.py'),'--authorize'],cwd=j.BASE,
                    creationflags=j.HIDE,stdout=sp.DEVNULL,stderr=sp.DEVNULL,timeout=320)
        if task.returncode!=0:raise UploadError('Giriş tamamlanamadı. İnterneti, test hesabını ve Google iznini kontrol edin.')
        return
    installed=desktop_client()
    deps()
    from google_auth_oauthlib.flow import InstalledAppFlow
    settings={"installed":dict(installed,
        auth_uri="https://accounts.google.com/o/oauth2/v2/auth",
        token_uri="https://oauth2.googleapis.com/token",redirect_uris=["http://localhost"])}
    flow=InstalledAppFlow.from_client_config(settings,[SCOPE],autogenerate_code_verifier=True)
    cred=flow.run_local_server(host="127.0.0.1",port=0,timeout_seconds=240,
        open_browser=True,authorization_prompt_message=None,prompt='consent select_account',
        access_type='offline',success_message="Basketbol Reji Odası uygulamasına dönüp bağlantı durumunu kontrol edin.")
    if not cred.refresh_token:raise UploadError("Google izin vermedi. Yeniden bağlanın.")
    if cred.granted_scopes is not None and SCOPE not in cred.granted_scopes:
        raise UploadError("YouTube yükleme izni verilmedi.")
    if active() or j.busy() or pending_sessions() or any(j.W.glob('yt-plan-*.bin')):
        raise UploadError("Etkin iş veya bekleyen yükleme planı var. Hesap değiştirilmedi.")
    if not (ROOT/'desktop.bin').exists():store(ROOT/'desktop.bin',installed)
    store(AUTH,dict(credentials=json.loads(cred.to_json()),account=secrets.token_hex(16),granted=time.time()))

def disconnect():
    (ROOT/'desktop.bin').unlink(missing_ok=True)
    AUTH.unlink(missing_ok=True)
    if ROOT.exists():
        for path in ROOT.glob('session-*.bin'):
            if not read(path).get('id'):path.unlink(missing_ok=True)
    for path in j.W.glob('yt-plan-*.bin'):path.unlink(missing_ok=True)
    STATUS.unlink(missing_ok=True)

def visibility(meta):
    try:value=meta['status']['privacyStatus']
    except (KeyError,TypeError):value=None
    if value not in PRIVACY.values():raise UploadError('Önce görünürlük seçin.')
    return value

def label_for(meta):
    value=visibility(meta)
    return next(name for name,code in PRIVACY.items() if code==value)

def metadata(title,description,privacy=None):
    if not title.strip() or len(title)>100 or any(x in title+description for x in '<>') or len(description.encode())>5000:
        raise UploadError('Başlık 1–100 karakter, açıklama en fazla 5000 bayt olmalı. < ve > kullanmayın.')
    if privacy not in PRIVACY.values():raise UploadError("Geçersiz gizlilik seçimi.")
    return {"snippet":{"title":title.strip(),"description":description,"categoryId":"17"},
            "status":{"privacyStatus":privacy}}

def planfile(c):
    return j.W/('yt-plan-'+j.jobid(c)+'.bin')

def arm(c,meta):
    visibility(meta)
    if len(c['join'])<2 or j.merged(c).exists():
        raise UploadError("Otomatik yükleme yalnızca yeni bir birleşik video için açılır.")
    store(planfile(c),dict(job=j.jobid(c),account=read(AUTH)['account'],meta=meta))

def on_merged(c):
    p=planfile(c)
    if not p.exists() or not j.merged(c).is_file():return
    plan=read(p)
    if plan['job']!=j.jobid(c):return
    visibility(plan['meta'])
    if plan['account']!=read(AUTH)['account']:raise UploadError("Google bağlantısı değişmiş. Yükleme başlatılmadı.")
    launch(j.merged(c),plan['meta'],automatic=True)
    p.unlink(missing_ok=True)

def lock():
    f=(j.W/'yt.lock').open('ab+')
    f.seek(0)
    try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
    except OSError:f.close();return None
    return f

def active():
    f=lock()
    if not f:return True
    f.close();return False

def test_clip():
    import hashlib
    path=j.BASE/'Gizli-Test.mp4'
    if not path.is_file() or path.stat().st_size!=18362 or hashlib.sha256(path.read_bytes()).hexdigest()!='b0a5303ccb30330637c90a3b913bcee6984785aba687dd7219f106d0e2bd4d87':
        raise UploadError('Deneme videosu doğrulanamadı. Hiçbir dosya gönderilmedi.')
    return path

def private_test(privacy):
    if privacy!='private':raise UploadError('Deneme için görünürlüğü Gizli seçin.')
    path=test_clip()
    meta=metadata('Basketbol Reji Odası • Gizli yükleme testi (5 sn)','Sessiz teknik deneme. Maç görüntüsü içermez.',privacy)
    launch(path,meta)

def launch(path,meta,automatic=False):
    visibility(meta)
    if active():raise UploadError('Bir yükleme zaten sürüyor.')
    file_id=j.stamp(path)
    ticket=j.W/('yt-ticket-'+secrets.token_hex(12)+'.bin')
    store(ticket,dict(stamp=file_id,meta=meta,automatic=automatic,account=read(AUTH)['account']))
    STOP.unlink(missing_ok=True)
    sp.Popen([str(j.PY),'-B',str(j.BASE/'tube.py'),ticket.name],cwd=j.BASE,
             creationflags=j.HIDE|sp.CREATE_NEW_PROCESS_GROUP,stdout=sp.DEVNULL,stderr=sp.DEVNULL)

def safe_url(url):
    u=urlsplit(url)
    if u.scheme!='https' or u.netloc not in ('www.googleapis.com','youtube.googleapis.com') or u.path!='/upload/youtube/v3/videos' or not u.query or u.fragment:
        raise UploadError("Geçersiz yükleme adresi.")
    return url

def session_file(stamp):
    return ROOT/('session-'+j.key(stamp)+'.bin')

def pending_metadata(path):
    p=session_file(j.stamp(path))
    if not p.exists():return None
    state=read(p)
    if state.get('id'):raise UploadError('Bu dosya zaten yüklendi. YouTube Studio’yu kontrol edin.')
    if state.get('review'):raise UploadError('Önce Studio’yu kontrol edin. Yeni deneme için bekleyen kaydı İptal ile kaldırın.')
    if state['account']!=read(AUTH)['account']:
        raise UploadError('Bu aktarım başka bir hesapla başlatıldı.')
    return state['meta']

def cancel_pending(path):
    if active():raise UploadError('Önce yüklemeyi duraklatın.')
    record=session_file(j.stamp(path))
    state=read(record)
    if state.get('id') or state['account']!=read(AUTH)['account']:
        raise UploadError('Aktarım iptal edilemedi.')
    record.unlink()
    j.save(STATUS,dict(phase='Aktarım iptal edildi. Video bilgisayarda duruyor.'))

def transfer(ticket,client,notify,wait,stopped):
    import random
    import requests
    stamp=ticket['stamp']
    path=Path(stamp[0])
    if j.stamp(path)!=stamp or not stamp[1]:raise UploadError('Dosya değişmiş veya boş.')
    total=stamp[1]
    statefile=session_file(stamp)
    state=read(statefile) if statefile.exists() else {}
    if state.get('id'):
        notify('Daha önce yüklendi',total,state['id']);return
    if state and (state['meta']!=ticket['meta'] or state['account']!=ticket['account']):
        raise UploadError('Bekleyen yüklemenin hesabı veya bilgileri farklı. Önceki ayarları kullanın.')
    url=state.get('url')
    if state.get('review'):
        raise UploadError('Önce Studio’yu kontrol edin. Yeniden denemek için bekleyen kaydı iptal edin.')
    privacy=visibility(ticket['meta'])
    if path.name=='Gizli-Test.mp4' and (privacy!='private' or path.resolve()!=test_clip().resolve()):
        raise UploadError('Deneme videosu yalnızca gizli yüklenebilir.')
    pos=0
    failures=0
    best=-1
    check=True
    with path.open('rb') as f:
        while not stopped():
            if j.stamp(path)!=stamp:raise UploadError('Dosya yükleme sırasında değişti.')
            try:
                if not url:
                    # A lost response must not cause an automatic second videos.insert.
                    store(statefile,dict(review=True,meta=ticket['meta'],account=ticket['account']))
                    payload=metadata(ticket['meta']['snippet']['title'],ticket['meta']['snippet']['description'],privacy)
                    r=client.post(API,params={'uploadType':'resumable','part':'snippet,status','notifySubscribers':'false'},
                        headers={'X-Upload-Content-Type':'video/mp4','X-Upload-Content-Length':str(total)},
                        json=payload,timeout=(15,60),allow_redirects=False)
                    if r.status_code in (200,201):
                        url=safe_url(r.headers['Location'])
                        state=dict(url=url,meta=ticket['meta'],account=ticket['account'])
                        store(statefile,state)
                        check=False
                        continue
                    if r.status_code in (400,401,403,429):
                        statefile.unlink(missing_ok=True)
                        if r.status_code==429:
                            retry=r.headers.get('Retry-After','')
                            raise UploadError('YouTube sınırı doldu. '+(retry+' saniye sonra tekrar deneyin.' if retry.isdigit() else 'Daha sonra tekrar deneyin.'))
                        raise UploadError('YouTube isteği reddetti. Google iznini, kanalınızı ve kotayı kontrol edin.')
                    raise UploadError('Yükleme başlangıcı doğrulanamadı. Önce Studio’yu kontrol edin.')
                else:
                    safe_url(url)
                    query=check or pos>=total
                    f.seek(pos)
                    data=b'' if query else f.read(min(total-pos,CHUNK))
                    span='*' if query else f'{pos}-{pos+len(data)-1}'
                    r=client.put(url,headers={'Content-Range':f'bytes {span}/{total}','Content-Type':'video/mp4'},
                        data=data,allow_redirects=False,timeout=(20,180))
                    if r.status_code in (200,201):
                        response=r.json()
                        vid=response.get('id','')
                        if not re.fullmatch('[a-zA-Z0-9_-]{11}',vid):raise UploadError('Video kimliği alınamadı. Studio’yu kontrol edin.')
                        actual=response.get('status',{}).get('privacyStatus')
                        store(statefile,dict(id=vid,requested=privacy,actual=actual))
                        if actual and actual!=privacy:
                            notify('Görünürlük farklı! Studio’yu kontrol edin',total,vid)
                        elif actual:notify('Yüklendi • '+label_for(ticket['meta']),total,vid)
                        else:notify('Yüklendi • Görünürlüğü Studio’da kontrol edin',total,vid)
                        return
                    if r.status_code==308:
                        match=re.fullmatch(r'bytes=0-(\d+)',r.headers.get('Range',''))
                        new=int(match[1])+1 if match else 0
                        if new>total:raise UploadError('Sunucunun bildirdiği konum geçersiz.')
                        if not query and new<=pos:raise requests.ConnectionError()
                        pos=new;check=False
                        if pos>best and pos<total:
                            best=pos
                            failures=0
                        if pos==total:
                            failures+=1
                            if failures>6:raise UploadError('Sunucu yanıtı bekleniyor. Studio’yu kontrol edin.')
                            wait(3)
                        notify('Yükleniyor',pos,None)
                        continue
                    if r.status_code in (404,410):
                        store(statefile,dict(review=True,meta=ticket['meta'],account=ticket['account']))
                        raise UploadError('Oturum sona erdi. Studio’yu kontrol edin ve gerekirse bekleyen kaydı iptal edin.')
                if r.status_code not in (408,429,500,502,503,504):
                    raise UploadError(f'YouTube HTTP {r.status_code}. İzin, kota ve kanal doğrulamasını kontrol edin.')
                retry=r.headers.get('Retry-After','')
                delay=int(retry) if retry.isdigit() else 0
            except (requests.ConnectionError,requests.Timeout,requests.exceptions.ChunkedEncodingError):
                delay=0
            if not url:
                raise UploadError('Başlangıç yanıtı alınamadı. Önce Studio’yu kontrol edin. Yerel video korundu.')
            failures+=1
            if failures>12:raise UploadError('Bağlantı kurulamadı. Yükle / sürdür ile devam edebilirsiniz.')
            check=True
            notify('Bağlantı bekleniyor',pos,None)
            wait(max(delay,min(120,2**min(7,failures)))+random.random())
    notify('Duraklatıldı',pos,None)

def worker(ticket):
    deps()
    import requests
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import AuthorizedSession
    from google.auth.exceptions import TransportError, RefreshError
    auth=read(AUTH)
    if auth['account']!=ticket['account']:raise UploadError('Google hesabı değişti.')
    cred=Credentials.from_authorized_user_info(auth['credentials'],[SCOPE])
    class Client(AuthorizedSession):
        def request(self,*args,**kw):
            try:r=super().request(*args,**kw)
            except RefreshError as exc:
                raise UploadError('Google izni yenilenemedi. YouTube sekmesinden yeniden bağlanın.') from exc
            except TransportError as exc:raise requests.ConnectionError() from exc
            if cred.token!=auth['credentials'].get('token'):
                auth['credentials']=json.loads(cred.to_json())
                store(AUTH,auth)
            return r
    total=ticket['stamp'][1]
    last=None
    def notify(phase,pos,vid):
        nonlocal last
        t=time.monotonic()
        if last is None or pos<last[1]:last=(t,pos)
        speed=max(0,pos-last[1])/max(.01,t-last[0])
        if phase!='Yükleniyor':speed=0;last=None
        j.save(STATUS,dict(name=Path(ticket['stamp'][0]).name,phase=phase,pos=pos,total=total,
                speed=speed,remaining=int((total-pos)/speed) if speed else None,id=vid))
    def wait(s):
        end=time.monotonic()+s
        while time.monotonic()<end and not STOP.exists():time.sleep(.5)
    notify('Bağlanıyor',0,None)
    try:
        if not j.POWER.exists():ct.windll.kernel32.SetThreadExecutionState(0x80000001)
        # Check Google access before creating any expensive upload session.
        from google.auth.transport.requests import Request
        import random
        for attempt in range(9):
            if STOP.exists():
                notify('Duraklatıldı',0,None)
                return
            try:
                cred.refresh(Request())
                auth['credentials']=json.loads(cred.to_json())
                store(AUTH,auth)
                break
            except RefreshError as exc:
                raise UploadError('Google izni yenilenemedi. Yeniden giriş yapıp Yükle / sürdür düğmesini kullanın.') from exc
            except (TransportError,requests.RequestException):
                if attempt==8:raise UploadError('İnternet bağlantısı kurulamadı. Yerel video hazır.')
                notify('İnternet bekleniyor',0,None)
                wait(min(120,2**(attempt+1))+random.random())
        with Client(cred,max_refresh_attempts=0) as client:transfer(ticket,client,notify,wait,STOP.exists)
    finally:ct.windll.kernel32.SetThreadExecutionState(0x80000000)

def error(exc):
    j.save(STATUS,dict(phase=str(exc) if isinstance(exc,UploadError) else 'Yükleme durdu. Google bağlantısını ve dosyayı kontrol edin.',error=True))
if __name__=='__main__':
    if sys.argv[1:]==['--authorize']:
        try:connect()
        except Exception:sys.exit(1)
        sys.exit(0)
    if len(sys.argv)!=2 or not re.fullmatch(r'yt-ticket-[a-f0-9]{24}\.bin',sys.argv[1]):sys.exit(2)
    p=j.W/sys.argv[1]
    guard=lock()
    try:
        ticket=read(p);p.unlink()
        if guard:worker(ticket)
    except Exception as exc:error(exc)
