"""Çevrimdışı işçi. Her kaynak için takip ve kodlama kayıtları ayrıdır."""
from jobs import *
import shutil,traceback,threading,contextlib,queue
os.environ.update(YOLO_OFFLINE='true',YOLO_AUTOINSTALL='false',YOLO_VERBOSE='false',YOLO_CONFIG_DIR=str(W/'yolo'),PIP_NO_INDEX='1')
def offline(event,args):
    if event in ('socket.connect','socket.getaddrinfo','socket.sendto'):raise OSError('Çevrimdışı çalışma etkin.')
sys.addaudithook(offline)
import tracking as z
import numpy as np
import cv2 as cv
import psutil
import performance
class Pause(Exception):pass
def check_pause():
    if FLAG.exists():raise Pause()
def sleep_guard(stop):
    k=ctypes.windll.kernel32
    last=None
    try:
        while not stop.is_set():
            prevent=not POWER.exists()
            if prevent!=last:
                if not k.SetThreadExecutionState(0x80000001 if prevent else 0x80000000):
                    print('Windows uyku isteğini kabul etmedi.',flush=True)
                last=prevent
            stop.wait(.7)
    finally:k.SetThreadExecutionState(0x80000000)
def kill(proc):
    if proc.poll() is None:
        with contextlib.suppress(OSError):proc.kill()
        proc.wait()
    for x in (proc.stdin,proc.stdout):
        if x:
            with contextlib.suppress(OSError):x.close()
def verify(path,n,fps,w,h,audio=False):
    data=meta(path)
    if (data['w'],data['h'],data['n'])!=(w,h,n) or abs(data['seconds']-n/fps)>.055 or (audio and not data['audio']):
        raise RuntimeError('Çıktı doğrulanamadı. '+str(path))
    if audio:
        streams=probe(path)['streams']
        aud=next(t for t in streams if t['codec_type']=='audio')
        if abs(float(aud['duration'])-data['seconds'])>.10:raise RuntimeError('Ses ve video süreleri uyuşmuyor.')
    for t in (0,max(0,data['seconds']-.3)) if audio else (0,):
        if not audio:break
        sp.run(['ffmpeg','-nostdin','-v','error','-xerror','-threads','2','-ss',str(t),'-i',str(path),
                '-frames:v','1','-an','-f','null','-'],check=True,creationflags=HIDE)
    return data
def offset(i,a):
    return str(max(0,i/a['fps']-.00001))
def fmt(p):
    return str(Path(p).resolve()).replace('\\','/').replace("'","'\\''")
class Job:
    def __init__(self,c):
        self.c=c
        self.s=progress(c)
        self.w,self.h,self.m=SIZES[c['size']]
        self.threads,self.cvtrack,self.cvrender,self.enc=CPU[c['cpu']]
        self.depth,self.limit=GPU[c['gpu']]
        self.t=0
        self.save_time=0
        self.model=None
        self.s['device']=''
        self.s['copy']=all(x in c['analysis'] for x in c['join'])
    def update(self,force=False):
        now=time.time()
        if force or now-self.t>=.85:
            self.t=now
            self.s['at']=now
            save(STATE,self.s)
            if force or now-self.save_time>=5:
                report(self.c,self.s)
                self.save_time=now
    def begin(self,phase,a,device):
        self.s.update(phase=phase,name=Path(a['path']).name,device=device,fps=0,join_speed=0)
        self.last=time.monotonic()
        self.last_count=None
        self.update(True)
    def tick(self,k,i,count,force=False):
        self.s[k][i]=count
        now=time.monotonic()
        if self.last_count is None:
            self.last_count=count;self.last=now
        elif now-self.last>=2 and count>self.last_count:
            speed=(count-self.last_count)/(now-self.last)
            old=self.s['fps']
            self.s['fps']=.75*old+.25*speed if old else speed
            self.last_count=count;self.last=now
            table=load(W/'rates.json',{})
            table[ratekey(self.c,k)]=round(self.s['fps'],3)
            save(W/'rates.json',table)
        self.update(force)
    def tracking(self,i,a):
        dest=track(a)
        if dest.exists():return
        self.begin('analysis',a,'CPU · YOLO11s')
        if self.model is None:
            import torch
            from ultralytics import YOLO
            self.model=YOLO(str((OUT/'yolo11s.pt').resolve(strict=True)))
            self.torch=torch
            torch.set_num_threads(self.threads)
        cv.setNumThreads(self.cvtrack)
        ls=cv.createLineSegmentDetector(cv.LSD_REFINE_STD)
        n=a['n'];partial=dest.with_suffix('.tmp')
        first=0
        if partial.exists():
            with partial.open('rb+') as f:
                pos=0
                for line in f:
                    if not line.endswith(b'\n'):break
                    try:json.loads(line)
                    except (ValueError,UnicodeError):break
                    first+=1;pos+=len(line)
                f.truncate(pos)
        if first>n:raise ValueError('Kayıt noktası uyuşmuyor.')
        if first==n:partial.replace(dest);return
        check_pause()
        start=max(0,first-1)
        print('Takip',a['path'],first,n,flush=True)
        self.tick('analysis',i,first,True)
        dec=z.decode(Path(a['path']),offset(start,a),n-start,True,self.threads)
        last=None
        lastflush=time.monotonic()
        try:
            with partial.open('ab') as f:
                for j in range(start,n):
                    data=dec.stdout.read(1280*720*3)
                    if len(data)!=1280*720*3:raise EOFError(f"Kaynakta beklenen kare eksik. {j}/{n}")
                    im=np.frombuffer(data,np.uint8).reshape(720,1280,3)
                    gray=cv.resize(cv.cvtColor(im,cv.COLOR_BGR2GRAY),(640,360),interpolation=cv.INTER_AREA)
                    if j>=first:
                        check_pause()
                        motion=z.motion(last,gray)
                        det=z.detect(self.model,im) if j%6==0 else None
                        if det is not None and self.torch.get_num_threads()!=self.threads:
                            self.torch.set_num_threads(self.threads)
                        vert=z.verticals(gray,ls) if j%6==0 else None
                        colors=z.color_candidates(im) if j%2==0 else []
                        f.write((json.dumps([motion,det,vert,colors],separators=(',',':'))+'\n').encode())
                        if time.monotonic()-lastflush>1 or j==n-1:
                            f.flush()
                            if j==n-1 or j%10==0:os.fsync(f.fileno())
                            lastflush=time.monotonic()
                            self.tick('analysis',i,j+1,j==n-1)
                    last=gray
            if dec.wait()!=0:raise RuntimeError('FFmpeg okuma hatası')
        finally:kill(dec)
        partial.replace(dest)
    def plan(self,a,d):
        path=d/'plan.npy'
        if path.exists():arr=np.load(path,allow_pickle=False)
        else:
            with track(a).open(encoding='utf8') as f:rows=[json.loads(row) for row in f]
            if len(rows)!=a['n']:raise ValueError('Eksik takip verisi')
            try:arr=z.plan(rows,a['fps'],self.c['zoom'])
            except RuntimeError as e:
                if 'oyuncu grubu' not in str(e):raise
                raise RuntimeError(f"{a['path']} içinde oyuncu grubu bulunamadı. Bu dosyayı yalnızca birleştirme listesine ekleyebilirsiniz.") from e
            with path.with_suffix('.tmp').open('wb') as f:np.save(f,arr)
            path.with_suffix('.tmp').replace(path)
        if arr.shape!=(a['n'],4) or not np.isfinite(arr).all():raise ValueError('Kadraj verisi hatalı.')
        return arr
    def code(self,hw,rate):
        g=str(max(1,round(float(Fraction(rate))/2)))
        common=['-g',g,'-bf','2','-flags','+cgop','-profile:v','high','-colorspace','bt709','-color_range','tv',
             '-color_primaries','bt709','-color_trc','bt709','-video_track_timescale',str(Fraction(rate).numerator)]
        if hw:return ['-c:v','h264_qsv','-preset','medium','-async_depth',str(self.depth),'-b:v',f'{self.m}M','-maxrate',f'{int(self.m*1.47)}M','-bufsize',f'{self.m*2}M','-idr_interval','0']+common
        return ['-c:v','libx264','-threads',str(self.enc),'-preset','veryfast','-crf','17','-maxrate',f'{int(self.m*1.47)}M','-bufsize',f'{self.m*2}M']+common
    def segment(self,i,a,first,clip,tmp,hw):
        w,h=self.w,self.h
        self.s['device']='Intel Quick Sync' if hw else 'CPU · x264'
        self.update(True)
        filt='unsharp=5:5:0.45:5:5:0,format='+('nv12' if hw else 'yuv420p')
        args=['ffmpeg','-nostdin','-v','error','-xerror','-y','-f','rawvideo','-pix_fmt','yuv420p',
              '-video_size',f'{w}x{h}','-framerate',a['rate'],'-i','pipe:0','-an','-filter_threads',str(self.cvtrack),
              '-vf',filt]+self.code(hw,a['rate'])+[str(tmp)]
        dec=z.decode(Path(a['path']),offset(first,a),len(clip),False,self.threads)
        enc=None
        def frame(x,y):
            size=x*y
            ar=np.empty(size*3//2,np.uint8)
            return ar,[ar[:size].reshape(y,x),*ar[size:].reshape(2,y//2,x//2)]
        try:
            enc=sp.Popen(args,stdin=sp.PIPE,bufsize=1024*1024,creationflags=HIDE)
            src,planes=frame(a['w'],a['h'])
            dst,targets=frame(w,h)
            for j,item in enumerate(clip):
                t=time.monotonic()
                if dec.stdout.readinto(src)!=src.nbytes:raise EOFError(f"Kare okunamadı. {first+j}")
                for k,(p,r) in enumerate(zip(planes,targets)):
                    mat=z.transform(item,p.shape[1],r.shape[1])
                    cv.warpAffine(p,mat,r.shape[::-1],dst=r,flags=cv.WARP_INVERSE_MAP|(cv.INTER_CUBIC if not k else cv.INTER_LINEAR))
                enc.stdin.write(dst)
                if hw and self.limit:time.sleep(max(0,1/self.limit-time.monotonic()+t))
                self.tick('render',i,first+j+1)
            enc.stdin.close()
            if enc.wait()!=0 or dec.wait()!=0:raise RuntimeError('Video kodlama hatası')
        finally:
            kill(dec)
            if enc:kill(enc)
        return verify(tmp,len(clip),a['fps'],w,h)
    def render(self,i,a):
        out=output(self.c,a)
        if out.exists():
            verify(out,a['n'],a['fps'],self.w,self.h,True)
            return
        cv.setNumThreads(self.cvrender)
        d=folder(self.c,a)
        d.mkdir(exist_ok=True)
        self.begin('render',a,'Kadraj hesaplanıyor')
        arr=self.plan(a,d)
        saved=d/'codec.json'
        choice=load(saved,{})
        hw=choice.get('hw',self.c['engine']!='CPU')
        paths=[]
        for first in range(0,a['n'],STEP):
            check_pause()
            clip=arr[first:first+STEP]
            filename=d/f'v{first:07d}.mp4'
            if filename.exists():
                verify(filename,len(clip),a['fps'],self.w,self.h)
            else:
                tmp=filename.with_suffix('.part.mp4')
                try:self.segment(i,a,first,clip,tmp,hw)
                except (BrokenPipeError,RuntimeError,OSError,sp.CalledProcessError):
                    if not hw or choice or self.c['engine']!='Otomatik':raise
                    traceback.print_exc()
                    hw=False
                    check_pause()
                    self.begin('render',a,'CPU · x264')
                    self.segment(i,a,first,clip,tmp,hw)
                choice={'hw':hw}
                save(saved,choice)
                tmp.replace(filename)
            paths.append(filename)
            self.tick('render',i,first+len(clip),True)
        check_pause()
        self.begin('mux',a,'Ses ve görüntü')
        self.assemble(paths,[a],out,True)


    def run_ffmpeg(self,cmd,seconds,final):
        proc=sp.Popen(cmd,stdout=sp.PIPE,stderr=None,creationflags=HIDE)
        t=time.monotonic()
        try:
            for line in proc.stdout:
                check_pause()
                if not line.startswith(b'out_time_us='):continue
                try:elapsed=float(line.split(b'=')[1])/1e6
                except ValueError:continue
                if final:
                    self.s['join']=min(.993,max(0,elapsed/seconds))
                    if elapsed>0:self.s['join_speed']=elapsed/max(.01,time.monotonic()-t)
                self.update()
            if proc.wait()!=0:raise RuntimeError('FFmpeg birleştirme hatası. Ayrıntılar için günlük dosyasını açın.')
        finally:kill(proc)
    def assemble(self,paths,sources,out,copy,hw=False):
        final=len(sources)>1
        rate=sources[0]['rate']
        fps=float(Fraction(rate))
        total=sum(a['n']/a['fps'] for a in sources)
        tmp=W/(out.stem+'.mux.mp4')
        cmd=['ffmpeg','-nostdin','-v','error','-progress','pipe:1','-nostats','-xerror','-y',
             '-filter_complex_threads',str(self.cvtrack)]
        filters=[]
        if copy:
            listing=W/(out.stem+'.ffconcat')
            content='ffconcat version 1.0\n'
            for j,p in enumerate(paths):
                content+="file '"+fmt(p)+"'\n"
                if final:content+='duration %.9f\n'%(sources[j]['n']/sources[j]['fps'])
            listing.write_text(content,encoding='utf8')
            cmd+=['-f','concat','-safe','0','-auto_convert','1','-i',str(listing)]
            video=['-map','0:v:0','-c:v','copy','-video_track_timescale',str(Fraction(rate).numerator)]
            idx=1
        else:
            for i,p in enumerate(paths):
                cmd+=['-threads','2','-i',str(p)]
                filters.append(f'[{i}:v:0]setpts=PTS-STARTPTS,scale={self.w}:{self.h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={self.w}:{self.h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={rate},format=yuv420p[v{i}]')
            fmtout='nv12' if hw else 'yuv420p'
            filters.append(''.join(f'[v{j}]' for j in range(len(paths)))+f'concat=n={len(paths)}:v=1:a=0,fps={rate},format={fmtout}[mix]')
            video=['-map','[mix]']+self.code(hw,rate)
            idx=len(paths)
        for j,a in enumerate(sources):
            seconds=a['n']/a['fps']
            if a['audio']:
                cmd+=['-i',a['path']]
                signal=f'[{idx}:a:0]aresample=48000,aformat=channel_layouts=stereo,apad'
                idx+=1
            else:signal='anullsrc=r=48000:cl=stereo'
            filters.append(signal+f',atrim=duration={seconds:.9f},asetpts=PTS-STARTPTS[a{j}]')
        filters.append(''.join(f'[a{j}]' for j in range(len(sources)))+f'concat=n={len(sources)}:v=0:a=1[sound]')
        cmd+=['-filter_complex',';'.join(filters)]+video+['-map','[sound]','-map_metadata','-1','-c:a','aac','-profile:a','aac_low','-ar','48000','-ac','2','-b:a','384k','-movflags','+faststart',str(tmp)]
        self.run_ffmpeg(cmd,total,final)
        check_pause()
        if copy:verify(tmp,sum(a['n'] for a in sources),fps,self.w,self.h,True)
        else:
            v=meta(tmp)
            if abs(v['seconds']-total)>max(.2,len(paths)*2/fps):raise RuntimeError('Birleşik süre uyuşmuyor.')
            verify(tmp,v['n'],fps,self.w,self.h,True)
        tmp.rename(out)
        if final:self.s['join']=1
    def merge(self):
        files=self.c['join']
        if not files or merged(self.c).exists():return
        lookup={a['id']:output(self.c,a) for a in self.c['analysis']}
        paths=[lookup.get(a['id'],Path(a['path'])) for a in files]
        videos=[meta(p) for p in paths]
        v=videos[0]
        copy=all(t['w']==self.w and t['h']==self.h and not t['rotate'] and t['codec']=='h264' and t['pix']=='yuv420p'
             and t['timescale']==v['timescale'] and t['rate']==v['rate'] and abs(t['fps']*t['seconds']-t['n'])<.2
             and (t['extra']==v['extra'] or all(a['id'] in lookup for a in files)) for t in videos)
        self.s['copy']=copy
        hw=not copy and self.c['engine']!='CPU'
        self.begin('join',{'path':merged(self.c)},'Görüntü kopyalama' if copy else 'Intel Quick Sync' if hw else 'CPU · x264')
        try:self.assemble(paths,files,merged(self.c),copy,hw)
        except (sp.CalledProcessError,RuntimeError):
            if not hw or self.c['engine']!='Otomatik':raise
            check_pause()
            self.begin('join',{'path':merged(self.c)},'CPU · x264')
            self.assemble(paths,files,merged(self.c),False,False)
    def run(self):
        validate(self.c)
        psutil.Process().nice({'Medium':psutil.BELOW_NORMAL_PRIORITY_CLASS,'High':psutil.NORMAL_PRIORITY_CLASS,
                                'Highest':psutil.NORMAL_PRIORITY_CLASS}[self.c['cpu']])
        print(dt.datetime.now(),self.c['size'],self.c['zoom'],self.c['cpu'],self.c['gpu'],flush=True)
        for i,a in enumerate(self.c['analysis']):
            check_pause()
            if not output(self.c,a).exists():self.tracking(i,a)
        self.model=None
        import gc
        gc.collect()
        for i,a in enumerate(self.c['analysis']):
            check_pause()
            self.render(i,a)
        check_pause()
        new_merge=bool(self.c['join']) and not merged(self.c).exists()
        self.merge()
        if new_merge:
            import tube
            try:tube.on_merged(self.c)
            except Exception as exc:tube.error(exc)
        self.s.update(phase='done',fps=0,device='',name='')
        self.update(True)
def main():
    guard=lock()
    if not guard:return
    stop=threading.Event()
    thr=threading.Thread(target=sleep_guard,args=(stop,),daemon=True)
    perf=threading.Thread(target=performance.monitor,args=(stop,),daemon=True)
    thr.start()
    perf.start()
    try:
        job=Job(config())
        try:job.run()
        except Pause:
            job.s=progress(job.c);job.s['phase']='paused'
            job.update(True)
        except Exception as e:
            traceback.print_exc()
            job.s=progress(job.c);job.s.update(phase='error',error=str(e) or type(e).__name__)
            job.update(True)
            sys.exit(1)
    finally:stop.set();thr.join(3);perf.join(3);guard.close()
if __name__=='__main__':main()
