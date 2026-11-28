"""Run only in a newly extracted source snapshot; never change system packages."""
import hashlib, importlib.util, json, os, platform, re, socket, subprocess, sys, time
import urllib.request
from pathlib import Path

work = Path(__file__).resolve().parent
root = work / 'snapshot'
logs = work / 'logs'
logs.mkdir(exist_ok=False)
started = time.monotonic()
result = {'checkpoint': '6e441821c20b373dad5db6003ecd4630a8f3a017', 'commands': []}

def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda: f.read(1024*1024), b''): h.update(b)
    return h.hexdigest()

def scrub(text):
    return text.replace(str(root), '<SNAPSHOT>').replace(str(work), '<QUALIFICATION>').replace(str(Path.home()), '<USER_HOME>')

def save():
    result['elapsed_seconds'] = round(time.monotonic()-started, 3)
    (work/'qualification.json').write_text(scrub(json.dumps(result, indent=2, ensure_ascii=False))+'\n')

env = dict(os.environ)
for name in list(env):
    if name.startswith(('PIP_', 'PYTHON', 'UV_')) or name in ('VIRTUAL_ENV', 'CONDA_PREFIX'):
        env.pop(name)
env.update(PATH='/usr/local/bin:/usr/bin:/bin', PIP_CONFIG_FILE=os.devnull,
           PIP_NO_CACHE_DIR='1', PIP_INDEX_URL='https://pypi.org/simple',
           PIP_DISABLE_PIP_VERSION_CHECK='1')

def run(label, args, timeout=1800):
    print(label+': running', flush=True)
    tick = time.monotonic()
    with (logs/(label+'.txt')).open('w') as out:
        p = subprocess.run(args, cwd=root, env=env, stdout=out, stderr=subprocess.STDOUT, timeout=timeout)
    result['commands'].append({'label': label, 'command':args, 'returncode':p.returncode,
                               'elapsed_seconds':round(time.monotonic()-tick,3)})
    save()
    print(label+': exit '+str(p.returncode), flush=True)
    if p.returncode: raise RuntimeError(label+' failed; retain logs')
    return (logs/(label+'.txt')).read_text()

try:
    assert not (root/'.git').exists()
    assert not (root/'.private').exists()
    assert not list(root.glob('.venv*'))
    payloads = [r['path'] for r in json.loads((root/'vendor/INVENTORY.json').read_text())
                if r['path'].endswith('.tar.gz') or r['path'].startswith('vendor/wheels/')]
    assert all(not (root/p).exists() for p in payloads)
    before = {str(p.relative_to(root)):sha(p) for p in root.rglob('*') if p.is_file()}
    system_python = Path('/usr/bin/python3').resolve()
    system_before = sha(system_python)
    result['initial_state'] = {'os_release':Path('/etc/os-release').read_text(), 'architecture':platform.machine(),
        'git_present':False, 'venv_present':False, 'runtime_cache_present':False,
        'omitted_vendor_payloads':len(payloads), 'pip_cache_enabled':False,
        'pip_index':'https://pypi.org/simple', 'system_python_version':platform.python_version(),
        'system_python_sha256':system_before, 'snapshot_files':len(before)}
    result['prerequisites'] = subprocess.check_output(['dpkg-query','-W','-f=${Package} ${Version}\n',
        'bubblewrap','ffmpeg','tshark','cmake','make','g++','pkg-config'],text=True).splitlines()
    result['snapshot_archive_sha256'] = sha(work/'source-snapshot.tar.gz')
    # Reproduce the pre-fix download path in a separate empty negative-test root.
    spec = importlib.util.spec_from_file_location('old_setup',work/'previous_setup.py')
    old = importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    old.ROOT = work/'negative-old-installer'
    try:
        old.archive('python-3.14.4.tar.gz',False)
        result['negative_old_installer'] = {'reproduced':False, 'result':'upstream reachable on this run'}
    except Exception as e:
        result['negative_old_installer'] = {'reproduced':True, 'exception':type(e).__name__, 'message':str(e)}
    save()
    setup_log = run('setup',['./start_gui.sh','setup'])
    result['python_fallback'] = {'primary_http_403_observed':'HTTP 403' in setup_log,
        'official_github_source_attempted':'https://github.com/astral-sh/python-build-standalone/releases/download/20260414/' in setup_log,
        'archive_sha256':sha(root/'.private/r6/downloads/python-3.14.4.tar.gz'),
        'espeak_archive_sha256':sha(root/'.private/r6/downloads/espeak-ng-1.52.0-source.tar.gz'),
        'remaining_download_partials':len(list((root/'.private/r6/downloads').glob('*.download')))}
    doctor = json.loads(run('doctor',['./start_gui.sh','doctor']))
    assert doctor['python']=='3.14.4' and doctor['receiver_isolation']=='ISOLATION_PASS'
    result['doctor']=doctor
    result['verify']=json.loads(run('verify',['./start_gui.sh','verify']))
    assert result['verify']['payload_mode']=='SOURCE_ONLY'
    py=str(root/'.venv-gui/bin/python')
    run('pip-check',[py,'-m','pip','check'])
    versions=json.loads(subprocess.check_output([py,'-c',
        'import importlib.metadata,json; print(json.dumps({d.metadata["Name"].lower().replace("_","-"):d.version for d in importlib.metadata.distributions()}))'],env=env,text=True))
    pins=dict(re.findall(r'^([A-Za-z0-9_.-]+)==([^\s]+)',(root/'gui/requirements-hashed.lock').read_text(),re.M))
    mismatches={name:[ver,versions.get(name.lower().replace('_','-'))] for name,ver in pins.items()
                if versions.get(name.lower().replace('_','-'))!=ver}
    assert not mismatches,mismatches
    result['locked_dependencies']={'checked':len(pins),'mismatches':mismatches,'lock_sha256':sha(root/'gui/requirements-hashed.lock')}
    run('tests',['./start_gui.sh','test'])
    import xml.etree.ElementTree as ET
    xml=root/'.private/r5/test-results.xml'
    if not xml.exists():
        candidates=list((root/'.private').rglob('test-results.xml'));assert len(candidates)==1,candidates;xml=candidates[0]
    suite=ET.parse(xml).getroot()
    suites=[suite] if suite.tag=='testsuite' else list(suite)
    result['tests']={key:sum(int(s.attrib.get(key,0)) for s in suites) for key in ('tests','failures','errors','skipped')}
    (logs/'test-results.xml').write_bytes(xml.read_bytes())
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    with (logs/'gui.txt').open('w') as output:
        gui=subprocess.Popen(['./start_gui.sh','start','--no-browser','--port',str(port)],cwd=root,env=env,stdout=output,stderr=subprocess.STDOUT)
        try:
            deadline=time.monotonic()+30
            while True:
                try:
                    with urllib.request.urlopen(f'http://127.0.0.1:{port}/_stcore/health',timeout=2) as response:
                        assert response.status==200 and response.read()==b'ok'
                    break
                except OSError:
                    if time.monotonic()>=deadline or gui.poll() is not None:raise
                    time.sleep(.25)
            result['gui_http_health']='PASS'
        finally:
            gui.terminate();gui.wait(timeout=20)
    assert all(sha(root/p)==h for p,h in before.items())
    assert sha(system_python)==system_before
    result['source_files_unchanged']=len(before)
    result['system_python_unchanged']=True
    result['verdict']='PASS'
except BaseException as error:
    result['verdict']='FAIL'
    result['error']=str(error)
    raise
finally:
    for path in logs.iterdir():
        if path.is_file():path.write_text(scrub(path.read_text()))
    save()
    print('QUALIFICATION: '+result.get('verdict','INCOMPLETE'),flush=True)
