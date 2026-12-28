"""Build the unsigned Windows installer from a clean public checkout."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / 'build-windows'
P = BUILD / 'payload'
R = P / 'runtime'
APP_FILES = ('Basketbol.pyw jobs.py engine.py performance.py tracking.py tube.py '
             'youtube_panel.py test_upload.py basketbol.ico Gizli-Test.mp4 requirements.txt').split()


def run(*args, **kwargs):
    sp.run(args, check=True, **kwargs)


def fetch(filename, url, digest):
    path = BUILD / filename
    run('curl.exe', '--proto', '=https', '--proto-redir', '=https', '-fsSL',
        '--retry', '3', '--max-time', '600', '-o', path, url)
    with path.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != digest:
            raise ValueError(f'Checksum mismatch: {filename}')
    return path


def stage(version):
    if sys.version_info[:3] != (3, 15, 2) or sys.maxsize < 2**32:
        raise RuntimeError('Requires CPython 3.15.2 x64')
    BUILD.mkdir()  # Never package leftovers from another run.
    src = Path(sys.base_prefix)
    for name in ('Lib', 'DLLs', 'tcl', 'abi3t-compat'):
        shutil.copytree(src/name, R/name, ignore=shutil.ignore_patterns(
            'site-packages', '__pycache__', 'test', '*.pyc', '*.pdb'))
    for name in ('python.exe', 'pythonw.exe', 'python3.dll', 'python315.dll', 'LICENSE.txt'):
        shutil.copy2(src/name, R)
    locations = [Path(os.environ[key])/'Microsoft Visual Studio'
                 for key in ('ProgramFiles', 'ProgramFiles(x86)')]
    crt = max((path for root in locations for path in root.glob(
        '*/*/VC/Redist/MSVC/*/x64/Microsoft.VC*.CRT') if (path/'msvcp140.dll').exists()),
        key=lambda path: tuple(map(int, path.parents[1].name.split('.'))))
    for dll in crt.glob('*.dll'):
        shutil.copy2(dll, R)
    (R/'python315._pth').write_text('.\nDLLs\nLib\nLib/site-packages\n..\nimport site\n')
    run(sys.executable, '-m', 'pip', '--isolated', 'install', '--disable-pip-version-check',
        '--no-cache-dir', '--only-binary=:all:', '--require-hashes', '--no-compile',
        '--target', R/'Lib/site-packages', '-r', ROOT/'windows.lock')
    for name in APP_FILES:
        shutil.copy2(ROOT/name, P)
    for name in ('jobs.py', 'KULLANIM.txt'):
        content = (ROOT/name).read_text(encoding='utf-8-sig')
        if name == 'jobs.py':
            content, count = re.subn(r"(?m)^VERSION='[^']+'$", f"VERSION='{version}'", content)
            if count != 1:
                raise ValueError('Version field missing')
        else:
            content = 'Basketbol Reji Odası • ' + version + '\n' + content.partition('\n')[2]
        (P/name).write_text(content, encoding='utf-8-sig')
    ff = fetch('ff.zip', 'https://github.com/GyanD/codexffmpeg/releases/download/9.1/ffmpeg-9.1-essentials_build.zip',
               'b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd')
    with zipfile.ZipFile(ff) as archive:
        for item in ('bin/ffmpeg.exe', 'bin/ffprobe.exe', 'LICENSE'):
            target = 'FFmpeg-LICENSE.txt' if item == 'LICENSE' else Path(item).name
            with archive.open('ffmpeg-9.1-essentials_build/'+item) as f, (P/target).open('wb') as out:
                shutil.copyfileobj(f, out)
    (P/'outputs').mkdir()
    url = 'https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11s.pt'
    fetch('payload/outputs/yolo11s.pt', url,
          '85a76fe86dd8afe384648546b56a7a78580c7cb7b404fc595f97969322d502d5')
    commit = sp.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    (P/'Bilesenler.txt').write_text(f"""Basketbol Reji Odası v{version}
https://github.com/mustafacanuyanik/Basketbol-Reji-Odasi/tree/{commit}
Python 3.15.2: runtime/LICENSE.txt
Python packages: runtime/Lib/site-packages/*.dist-info
https://github.com/ultralytics/ultralytics/tree/v8.4.226
YOLO11s: {url}
FFmpeg/FFprobe 9.1: FFmpeg-LICENSE.txt
https://github.com/GyanD/codexffmpeg/releases/tag/9.1
https://ffmpeg.org/releases/ffmpeg-9.1.tar.xz
""", encoding='utf-8-sig')


def compile_and_test(version):
    installer = fetch('inno.exe', 'https://github.com/jrsoftware/issrc/releases/download/is-6_7_4/innosetup-6.7.4.exe',
                      'a549929319f9120716677c685535ca4671e4b937b5fdc87e2585f32d8eb30e8c')
    compiler = BUILD/'compiler'
    run(installer, '/CURRENTUSER', '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART',
        '/NOICONS', '/TASKS=', '/DIR='+str(compiler))
    shutil.copy2(ROOT/'windows.iss', BUILD)
    run(compiler/'ISCC.exe', '/Q', '/DBuildVersion='+version, 'windows.iss', cwd=BUILD)
    exe = BUILD/'dist/Setup.exe'
    dest = BUILD/'Test Install'
    run(exe, '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/TASKS=', '/DIR='+str(dest))
    py = dest/'runtime/python.exe'
    env = dict(os.environ, PATH=str(Path(os.environ['SystemRoot'])/'System32'))
    try:
        if (dest/'proje.json').exists() or (dest/'work').exists():
            raise RuntimeError('Unexpected user state')
        for command in (['Basketbol.pyw', '--test'], ['-m', 'unittest', 'test_upload'],
                        ['-c', SMOKE, version]):
            run(py, '-B', *command, cwd=dest, env=env, timeout=300)
    finally:
        run(dest/'unins000.exe', '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART')
    with exe.open('rb') as f:
        print('Setup.exe SHA256', hashlib.file_digest(f, 'sha256').hexdigest())


SMOKE = """
import engine, jobs, tube, sys, shutil
from ultralytics import YOLO
assert jobs.VERSION == sys.argv[1] and not tube.configured() and not tube.AUTH.exists()
engine.z.detect(YOLO('outputs/yolo11s.pt'), engine.np.zeros((720,1280,3), dtype='uint8'))
a = tube.test_clip()
b = jobs.BASE/'second.mp4'
shutil.copyfile(a, b)
c = jobs.config()
c.update(size='FHD', engine='CPU', cpu='Medium', gpu='Medium', analysis=[], join=[jobs.meta(a), jobs.meta(b)])
engine.Job(c).run()
video = jobs.meta(jobs.merged(c))
assert (video['w'],video['h'],video['seconds']) == (1920,1080,10)
"""

if __name__ == '__main__':
    tag = sys.argv[1]
    if not re.fullmatch(r'v(?:0|[1-9][0-9]{0,4})(?:[.](?:0|[1-9][0-9]{0,4})){2}', tag):
        raise ValueError('Expected vX.Y.Z')
    version = tag[1:]
    if max(map(int, version.split('.'))) > 65535:
        raise ValueError('Windows version overflow')
    stage(version)
    compile_and_test(version)
