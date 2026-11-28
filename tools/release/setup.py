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
ESPEAK_BUILD_REVISION=3
# Upstream speech.h explicitly permits overriding N_PATH_HOME. Its default of
# 160 bytes truncates phoneme filenames in nested GitHub download directories.
# Use Linux PATH_MAX for every compilation unit; synthesis sources stay intact.
ESPEAK_PATH_CAPACITY=4096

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

def write_receipt(path,record):
 """Publish completion only after the entire corresponding operation succeeds."""
 with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,
                                  prefix=path.name+'.',suffix='.tmp',delete=False) as f:
  tmp=Path(f.name)
  try:json.dump(record,f,indent=2,ensure_ascii=False)
  except BaseException:
   tmp.unlink(missing_ok=True)
   raise
 try:tmp.replace(path)
 finally:tmp.unlink(missing_ok=True)

def receipt_valid(path,root,identity):
 try:
  record=json.loads(path.read_text())
  if record.get('identity')!=identity or not record.get('files'):return False
  for name,expected in record['files'].items():
   p=root/name
   if Path(name).is_absolute() or not p.resolve().is_relative_to(root.resolve()):return False
   if not p.is_file() or digest(p)!=expected:return False
  return True
 except (OSError,ValueError,TypeError,AttributeError):return False

def patch_espeak_source(source):
 """Build-system-only fixes for the SHA-256-pinned eSpeak NG 1.52.0 archive.

 CMake's VERBATIM escapes each argument for the generated shell commands,
 including parentheses in paths. The synthesis C/C++ sources are untouched.
 """
 patches=[
  ('cmake/deps.cmake','  set(HAVE_LIBSONIC ON)\nelse()\n  FetchContent_Declare',
   '  set(HAVE_LIBSONIC ON)\nelseif (USE_LIBSONIC)\n  FetchContent_Declare',1),
  ('src/CMakeLists.txt','    speak-ng ALL\n','    speak-ng ALL\n    VERBATIM\n',1),
  ('cmake/data.cmake','add_custom_command(\n','add_custom_command(\n  VERBATIM\n',4),
  ('cmake/docs.cmake','add_custom_command(\n','add_custom_command(\n  VERBATIM\n',2),
 ]
 for name,old,new,count in patches:
  path=source/name;text=path.read_text()
  if text.count(new)==count:continue
  if new in text or text.count(old)!=count:
   raise RuntimeError(bilingual('Règle CMake eSpeak inattendue : '+name+'. Correctif refusé.',
                                'Unexpected eSpeak CMake rule: '+name+'. Patch refused.'))
  path.write_text(text.replace(old,new))

def prepare_espeak_source(local,offline):
 name='espeak-ng-1.52.0-source.tar.gz'
 identity={'archive_sha256':DOWNLOADS[name][1],'build_revision':ESPEAK_BUILD_REVISION}
 sources=local/'espeak-source';source=sources/'espeak-ng-1.52.0';stamp=local/'espeak-source-ready.json'
 # Always verify the archive, including when resuming a previously prepared tree.
 src=archive(name,offline)
 if receipt_valid(stamp,source,identity):return source,identity
 stamp.unlink(missing_ok=True)
 extract(src,sources)
 patch_espeak_source(source)
 # Track archive inputs only: eSpeak writes compile_prog_log into phsource.
 # Generated files must not invalidate an otherwise reusable source tree.
 with tarfile.open(src) as tf:
  inputs=[Path(m.name).relative_to(source.name) for m in tf if m.isfile()]
 files={str(name):digest(source/name) for name in sorted(inputs)}
 write_receipt(stamp,{'identity':identity,'files':files})
 return source,identity

def check_espeak_runtime(prefix):
 binary=prefix/'bin/espeak-ng'
 env=dict(os.environ,ESPEAK_DATA_PATH=str(prefix/'share'))
 version=subprocess.run([str(binary),'--version'],env=env,check=True,capture_output=True,text=True,timeout=30)
 if '1.52.0' not in version.stdout:raise RuntimeError(bilingual('Version eSpeak incorrecte.','Incorrect eSpeak version.'))
 for language,text in [('fr','Essai de synthèse locale.'),('en','Local synthesis test.')]:
  speech=subprocess.run([str(binary),'--stdout','-v',language,text],env=env,check=True,capture_output=True,timeout=30).stdout
  if not (speech.startswith(b'RIFF') and speech[8:12]==b'WAVE' and len(speech)>44):
   raise RuntimeError(bilingual('Synthèse eSpeak invalide : '+language,'Invalid eSpeak synthesis: '+language))

def install_espeak(local,offline):
 espeak=local/'espeak';build=local/'espeak-build';stamp=local/'espeak-installed.json'
 identity={'archive_sha256':DOWNLOADS['espeak-ng-1.52.0-source.tar.gz'][1],
           'build_revision':ESPEAK_BUILD_REVISION,'prefix':str(espeak.resolve())}
 if receipt_valid(stamp,espeak,identity):
  check_espeak_runtime(espeak)
  return
 # An executable alone is not evidence of a completed data installation.
 stamp.unlink(missing_ok=True)
 source,_=prepare_espeak_source(local,offline)
 print(bilingual('Configuration ou reprise de la compilation eSpeak NG 1.52.0.',
                 'Configuring or resuming the eSpeak NG 1.52.0 build.'),flush=True)
 try:
  path_flag='-DN_PATH_HOME='+str(ESPEAK_PATH_CAPACITY)
  subprocess.run(['cmake','-S',str(source),'-B',str(build),'-DCMAKE_INSTALL_PREFIX='+str(espeak),'-DBUILD_SHARED_LIBS=OFF','-DUSE_ASYNC=OFF','-DUSE_MBROLA=OFF','-DUSE_LIBSONIC=OFF','-DUSE_LIBPCAUDIO=OFF','-DCMAKE_C_FLAGS='+path_flag,'-DCMAKE_CXX_FLAGS='+path_flag],check=True)
  subprocess.run(['cmake','--build',str(build),'-j','2'],check=True)
  subprocess.run(['cmake','--install',str(build)],check=True)
  check_espeak_runtime(espeak)
 except (subprocess.SubprocessError,OSError) as error:
  raise RuntimeError(bilingual('Compilation ou vérification eSpeak incomplète. Relancer ./start_gui.sh setup pour reprendre ; sources et objets conservés.',
                               'eSpeak build or verification incomplete. Rerun ./start_gui.sh setup to resume; sources and objects retained.')) from error
 # CMake lists every installed dictionary, voice and executable. Hash all of them
 # so a missing file after an interrupted installation cannot be silently skipped.
 files={}
 for name in (build/'install_manifest.txt').read_text().splitlines():
  path=Path(name)
  if not path.resolve().is_relative_to(espeak.resolve()):
   raise RuntimeError(bilingual('Chemin installé eSpeak inattendu.','Unexpected eSpeak install path.'))
  files[str(path.relative_to(espeak))]=digest(path)
 write_receipt(stamp,{'identity':identity,'files':files})
 print(bilingual('eSpeak installé et vérifié (données vocales, synthèse FR/EN).',
                 'eSpeak installed and verified (voice data, FR/EN synthesis).'),flush=True)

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
 install_espeak(local,args.offline)
 browsers=ROOT/'vendor/chromium-1255.tar.gz'
 if browsers.exists() and not (local/'browsers/chromium_headless_shell-1255').exists():
  if digest(browsers)!='632cc29847da9d5f2e6a309cce98aae61002a0ce8cce56444ff04bd9bee3f01a':raise RuntimeError('Browser archive digest mismatch')
  extract(browsers,local/'browsers')
 subprocess.run([py,'-m','pip','check'],check=True)
 print('FR: Installation locale terminée. ./start_gui.sh doctor puis ./start_gui.sh\nEN: Local setup complete. Run ./start_gui.sh doctor then ./start_gui.sh')
if __name__=='__main__':
 try:main()
 except RuntimeError as error:raise SystemExit(str(error)) from None
