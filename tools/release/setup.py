"""Project-local installation. Never invokes sudo, apt, or changes system Python."""
import argparse,hashlib,http.client,json,os,platform,shutil,subprocess,tarfile,tempfile,time,urllib.error,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
DOWNLOADS={
 'python-3.14.4.tar.gz':((
  'https://releases.astral.sh/github/python-build-standalone/releases/download/20260414/cpython-3.14.4%2B20260414-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz',
  'https://github.com/astral-sh/python-build-standalone/releases/download/20260414/cpython-3.14.4%2B20260414-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz',
 ),'fe9a9c32d13870af632cbac3dfc7528ae53597e94472aa4c7d6a42e8166136cd'),
 'espeak-ng-1.52.0-source.tar.gz':((
  'https://github.com/espeak-ng/espeak-ng/archive/refs/tags/1.52.0.tar.gz',
  'https://codeload.github.com/espeak-ng/espeak-ng/tar.gz/refs/tags/1.52.0',
 ),'bb4338102ff3b49a81423da8a1a158b420124b055b60fa76cfb4b18677130a23')}
# Bound network inactivity, elapsed transfer time and retries independently.
# A transfer deadline is checked between reads; an in-flight socket operation
# can take up to REQUEST_TIMEOUT additional seconds. TLS verification stays on.
REQUEST_TIMEOUT=30
TRANSFER_TIMEOUT=180
ATTEMPTS_PER_SOURCE=2
RETRY_DELAY=1
CHUNK_SIZE=1024*1024

def bilingual(fr,en):
 return 'FR: '+fr+'\nEN: '+en

class ChecksumError(RuntimeError):
 pass

def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(CHUNK_SIZE),b''):h.update(chunk)
 return h.hexdigest()

def check_digest(path,expected):
 actual=digest(path)
 if actual!=expected:
  raise ChecksumError(bilingual(
   f'SHA-256 incorrect pour {path.name} : attendu {expected}, obtenu {actual}. Extraction refusée.',
   f'SHA-256 mismatch for {path.name}: expected {expected}, got {actual}. Extraction refused.'))

def download(url,path):
 deadline=time.monotonic()+TRANSFER_TIMEOUT
 request=urllib.request.Request(url,headers={'User-Agent':'C2Spectrum-SAT-E1-setup/1'})
 with urllib.request.urlopen(request,timeout=REQUEST_TIMEOUT) as response,path.open('wb') as target:
  size=response.headers.get('Content-Length');received=0
  while True:
   if time.monotonic()>=deadline:raise TimeoutError('transfer deadline')
   # read1 avoids waiting for a full megabyte from a slowly trickling server.
   chunk=response.read1(CHUNK_SIZE)
   if not chunk:break
   target.write(chunk);received+=len(chunk)
  if size is not None and received!=int(size):
   raise http.client.IncompleteRead(b'',max(0,int(size)-received))

def failure_reason(error):
 if isinstance(error,ChecksumError):return str(error)
 if isinstance(error,urllib.error.HTTPError):
  return bilingual(f'Le serveur a répondu HTTP {error.code}.',f'The server returned HTTP {error.code}.')
 reason=error.reason if isinstance(error,urllib.error.URLError) else error
 if isinstance(reason,TimeoutError):
  return bilingual('Délai de téléchargement dépassé.','Download timed out.')
 if isinstance(error,http.client.HTTPException):
  return bilingual('Réponse HTTP interrompue ou incomplète.','Interrupted or incomplete HTTP response.')
 return bilingual(f'Échec réseau ou fichier local ({type(reason).__name__}): {reason}',
                  f'Network or local file failure ({type(reason).__name__}): {reason}')

def archive(name,offline):
 bundled=ROOT/'vendor'/name;cache=ROOT/'.private/r6/downloads'/name
 urls,expected=DOWNLOADS[name]
 if bundled.exists():
  check_digest(bundled,expected)
  return bundled
 # Remove the old installer's incomplete, unverified download, if present.
 cache.with_suffix('.download').unlink(missing_ok=True)
 if cache.exists():
  try:check_digest(cache,expected)
  except ChecksumError as error:
   cache.unlink()
   print(str(error)+'\n'+bilingual('Archive corrompue supprimée du cache.','Corrupt archive removed from cache.'),flush=True)
  else:return cache
 if offline:
  raise RuntimeError(bilingual('Archive hors ligne vérifiée absente : '+name+'. Relancer setup avec accès Internet ou fournir une archive valide.',
                              'Verified offline archive missing: '+name+'. Rerun setup with Internet access or supply a valid archive.'))
 cache.parent.mkdir(parents=True,exist_ok=True)
 failures=[]
 for url in urls:
  for attempt in range(1,ATTEMPTS_PER_SOURCE+1):
   print(bilingual(f'Téléchargement de {name}, tentative {attempt}/{ATTEMPTS_PER_SOURCE} : {url}',
                   f'Downloading {name}, attempt {attempt}/{ATTEMPTS_PER_SOURCE}: {url}'),flush=True)
   # Unique temporary files also prevent concurrent attempts sharing a partial.
   with tempfile.NamedTemporaryFile(dir=cache.parent,prefix=name+'.',suffix='.download',delete=False) as f:tmp=Path(f.name)
   try:
    download(url,tmp)
    check_digest(tmp,expected)
    tmp.replace(cache)  # Only a verified complete archive enters the cache.
    print(bilingual('SHA-256 vérifié : '+name+'.','SHA-256 verified: '+name+'.'),flush=True)
    return cache
   except (OSError,urllib.error.URLError,http.client.HTTPException,ChecksumError) as error:
    detail=failure_reason(error)
    if isinstance(error,urllib.error.HTTPError):error.close()
    failures.append(f'{url} [{attempt}/{ATTEMPTS_PER_SOURCE}]\n{detail}')
    print(detail,flush=True)
    # Retrying a forbidden/missing URL or wrong bytes cannot repair that source.
    permanent=isinstance(error,ChecksumError) or (isinstance(error,urllib.error.HTTPError) and
               400<=error.code<500 and error.code not in (408,429))
    if permanent:break
    if attempt<ATTEMPTS_PER_SOURCE:time.sleep(RETRY_DELAY*attempt)
   finally:
    tmp.unlink(missing_ok=True)
 raise RuntimeError(bilingual(
  f'Impossible de télécharger une archive vérifiée pour {name}. Toutes les sources ont échoué ; aucun fichier non vérifié conservé. Vérifier le réseau/proxy puis relancer setup.',
  f'Could not download a verified archive for {name}. All sources failed; no unverified file retained. Check the network/proxy and rerun setup.')+'\n'+'\n'.join(failures))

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
 cmd=[py,'-m','pip','install','--timeout',str(REQUEST_TIMEOUT),'--retries','2','--require-hashes','-r',str(ROOT/'gui/requirements-hashed.lock')]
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
if __name__=='__main__':
 try:main()
 except RuntimeError as error:raise SystemExit(str(error)) from None
