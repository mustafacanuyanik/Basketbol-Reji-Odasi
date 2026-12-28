"""Windows hız isteği, yalnızca düzenleyici ve kendi FFmpeg alt işlemleri için."""
import ctypes as ct
from ctypes import wintypes as wt
import os,psutil
from pathlib import Path
kernel=ct.WinDLL('kernel32',use_last_error=True)
class PowerState(ct.Structure):
    _fields_=[('Version',wt.ULONG),('ControlMask',wt.ULONG),('StateMask',wt.ULONG)]
kernel.OpenProcess.argtypes=[wt.DWORD,wt.BOOL,wt.DWORD]
kernel.OpenProcess.restype=wt.HANDLE
kernel.CloseHandle.argtypes=[wt.HANDLE]
for fn in (kernel.GetProcessInformation,kernel.SetProcessInformation):
    fn.argtypes=[wt.HANDLE,ct.c_int,ct.POINTER(PowerState),wt.DWORD]
    fn.restype=wt.BOOL
POWER_THROTTLING=4
EXECUTION_SPEED=1
def qos(pid,enabled=None):
    h=kernel.OpenProcess(0x1000|0x200,False,pid)
    if not h:raise ct.WinError(ct.get_last_error())
    try:
        state=PowerState(1,0,0)
        def call(fn):
            if not fn(h,POWER_THROTTLING,ct.byref(state),ct.sizeof(state)):
                raise ct.WinError(ct.get_last_error())
        call(kernel.GetProcessInformation)
        if enabled is not None:
            if enabled:state.ControlMask|=EXECUTION_SPEED
            else:state.ControlMask&=~EXECUTION_SPEED
            state.StateMask&=~EXECUTION_SPEED
            call(kernel.SetProcessInformation)
            call(kernel.GetProcessInformation)
        return state.ControlMask,state.StateMask
    finally:kernel.CloseHandle(h)


import threading,sys,json,time
ROOT=Path(__file__).resolve().parent
WORK=ROOT/'work'/'full'
NORMAL=WORK/'windows_normal'
STATUS=WORK/'performans.json'
def publish(pid,enabled,error):
    tmp=STATUS.with_suffix(f'.{os.getpid()}.tmp')
    try:
        tmp.write_text(json.dumps(dict(pid=pid,enabled=enabled,error=error,at=time.time())),encoding='utf8')
        tmp.replace(STATUS)
    except OSError:pass

def monitor(stop,worker=None):
    """Bu işin analiz ve video işlemlerini izle. Sistem güç planını değiştirme."""
    p=worker or psutil.Process()
    last={}
    last_report=None
    while not stop.is_set() and p.is_running():
        enabled=not NORMAL.exists()
        current={}
        error=''
        try:
            processes=[p]
            for child in p.children():
                try:
                    if child.name().lower()=='ffmpeg.exe':processes.append(child)
                except psutil.NoSuchProcess:pass
            for proc in processes:
                ident=(proc.pid,proc.create_time())
                if last.get(ident)!=enabled:
                    if not proc.is_running():continue
                    try:
                        mask,state=qos(proc.pid,enabled)
                        if bool(mask&1)!=enabled or (enabled and state&1):
                            raise RuntimeError('Windows hız ayarını uygulamadı.')
                    except (OSError,RuntimeError) as exc:
                        if proc.is_running():error=str(exc)
                        continue
                current[ident]=enabled
        except psutil.NoSuchProcess:
            if not p.is_running():break
        except (psutil.Error,OSError) as exc:error=str(exc)
        last=current
        report=(p.pid,enabled,error)
        if report!=last_report:
            publish(*report)
            last_report=report
        stop.wait(.8)

if __name__=='__main__':
    # Güncelleme anında açık olan eski işçinin sonuna kadar çalışır.
    pid=int(sys.argv[1])
    worker=psutil.Process(pid)
    if (worker.name().lower()=='python.exe' and str(ROOT/'engine.py') in worker.cmdline()
            and Path(worker.cwd())==ROOT and abs(worker.create_time()-float(sys.argv[2]))<.01):
        monitor(threading.Event(),worker)
