"""Project-local installation. Never invokes sudo, apt, or changes system Python."""
import argparse,hashlib,json,os,platform,shutil,subprocess,tarfile,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
DOWNLOADS={
 'python-3.14.4.tar.gz':('https://releases.astral.sh/github/python-build-standalone/releases/download/20260414/cpython-3.14.4%2B20260414-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz','fe9a9c32d13870af632cbac3dfc7528ae53597e94472aa4c7d6a42e8166136cd'),
 'espeak-ng-1.52.0-source.tar.gz':('https://github.com/espeak-ng/espeak-ng/archive/refs/tags/1.52.0.tar.gz','bb4338102ff3b49a81423da8a1a158b420124b055b60fa76cfb4b18677130a23')}
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else hashlib.sha256(f.read()).hexdigest()
def archive(name,offline):
 bundled=ROOT/'vendor'/name;cache=ROOT/'.private/r6/downloads'/name
 p=bundled if bundled.exists() else cache;url,expected=DOWNLOADS[name]
 if not p.exists():
  if offline:raise RuntimeError('Missing offline archive / Archive hors ligne absente: '+name)
  p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix('.download');urllib.request.urlretrieve(url,tmp);tmp.replace(p)
 if digest(p)!=expected:raise RuntimeError('SHA-256 mismatch: '+name)
 return p

def extract(src,dest):
 dest.mkdir(parents=True,exist_ok=True)
 with tarfile.open(src) as tf:
  for member in tf:
   target=(dest/member.name).resolve()
   if not target.is_relative_to(dest.resolve()):raise RuntimeError('Unsafe archive path')
   if member.issym() or member.islnk():
    link=((target.parent if member.issym() else dest)/member.linkname).resolve()
    if not link.is_relative_to(dest.resolve()):raise RuntimeError('Unsafe archive link')
   if member.isdev():raise RuntimeError('Device archive member rejected')
  tf.extractall(dest)

def main():
 a=argparse.ArgumentParser();a.add_argument('--offline',action='store_true');args=a.parse_args()
 if platform.system()!='Linux' or platform.machine() not in ('x86_64','amd64'):raise SystemExit('Linux x86-64 required / requis; Windows uses WSL2.')
 needed=['bwrap','ffmpeg','tshark','cmake','make','g++','pkg-config'];missing=[n for n in needed if not shutil.which(n)]
 if missing:raise SystemExit('Missing prerequisites / Prérequis absents: '+', '.join(missing)+'\nSee INSTALL_LINUX.md; no system package is installed automatically.')
 local=ROOT/'.private/r6';python=local/'runtime/python/bin/python3.14';venv=ROOT/'.venv-gui'
 if not python.exists():extract(archive('python-3.14.4.tar.gz',args.offline),local/'runtime')
 if not (venv/'bin/python').exists():subprocess.run([str(python),'-m','venv',str(venv)],check=True)
 py=str(venv/'bin/python');subprocess.run([py,'-c','import sys; assert sys.version_info[:3]==(3,14,4)'],check=True)
 cmd=[py,'-m','pip','install','--require-hashes','-r',str(ROOT/'gui/requirements-hashed.lock')]
 if list((ROOT/'vendor/wheels').glob('*.whl')):cmd+=['--no-index','--find-links',str(ROOT/'vendor/wheels')]
 elif args.offline:raise SystemExit('Offline wheels missing / Paquets hors ligne absents')
 subprocess.run(cmd,check=True,cwd=ROOT)
 espeak=local/'espeak'
 if not (espeak/'bin/espeak-ng').exists():
  sources=local/'espeak-source';extract(archive('espeak-ng-1.52.0-source.tar.gz',args.offline),sources);source=sources/'espeak-ng-1.52.0';build=local/'espeak-build'
  deps=source/'cmake/deps.cmake';text=deps.read_text();old='  set(HAVE_LIBSONIC ON)\nelse()\n  FetchContent_Declare'
  if old in text:deps.write_text(text.replace(old,'  set(HAVE_LIBSONIC ON)\nelseif (USE_LIBSONIC)\n  FetchContent_Declare',1))
  # Build-only patch: do not fetch a dependency explicitly disabled by this build.
  subprocess.run(['cmake','-S',str(source),'-B',str(build),'-DCMAKE_INSTALL_PREFIX='+str(espeak),'-DBUILD_SHARED_LIBS=OFF','-DUSE_ASYNC=OFF','-DUSE_MBROLA=OFF','-DUSE_LIBSONIC=OFF','-DUSE_LIBPCAUDIO=OFF'],check=True)
  subprocess.run(['cmake','--build',str(build),'-j','2'],check=True);subprocess.run(['cmake','--install',str(build)],check=True)
 browsers=ROOT/'vendor/chromium-1255.tar.gz'
 if browsers.exists() and not (local/'browsers/chromium_headless_shell-1255').exists():
  if digest(browsers)!='632cc29847da9d5f2e6a309cce98aae61002a0ce8cce56444ff04bd9bee3f01a':raise RuntimeError('Browser archive digest mismatch')
  extract(browsers,local/'browsers')
 subprocess.run([py,'-m','pip','check'],check=True)
 print('FR: Installation locale terminée. ./start_gui.sh doctor puis ./start_gui.sh\nEN: Local setup complete. Run ./start_gui.sh doctor then ./start_gui.sh')
if __name__=='__main__':main()
