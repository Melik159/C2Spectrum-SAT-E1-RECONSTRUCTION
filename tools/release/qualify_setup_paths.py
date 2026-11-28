"""Explicit opt-in, clean source-ZIP installation matrix; never installs OS packages.

Run on Ubuntu 22.04 with documented system prerequisites already present:
python3 tools/release/qualify_setup_paths.py --zip source.zip --output NEW_DIRECTORY
The last case interrupts a real native compilation, then resumes it. This is a
network/CPU/disk-intensive release check, not part of normal application startup.
Raw logs stay under the requested output directory; redact personal paths before
including evidence in a distribution. No scientific/GUI source is edited.
"""
import argparse
import hashlib
import json
import os
import platform
import signal
import subprocess
import time
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

CASES = [('spaces', 'C2Spectrum SAT E1'),
         ('parentheses', 'C2Spectrum-(essai)'),
         ('accents', 'Télécom-éàç/étude-E1'),
         ('github_repeated', 'C2Spectrum-SAT-E1-RECONSTRUCTION-main (1) (1)/'
                             'C2Spectrum-SAT-E1-RECONSTRUCTION-main')]


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):h.update(block)
    return h.hexdigest()


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')


def unpack(archive, root):
    root.mkdir(parents=True)
    with zipfile.ZipFile(archive) as z:
        top = {Path(i.filename).parts[0] for i in z.infolist()}
        if len(top) != 1:raise ValueError('Expected one GitHub snapshot root')
        for item in z.infolist():
            relative = Path(*Path(item.filename).parts[1:])
            if item.is_dir() or relative == Path('.'):continue
            dest = root / relative
            if not dest.resolve().is_relative_to(root.resolve()):raise ValueError('Unsafe ZIP member')
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(z.read(item))
            dest.chmod(0o755 if item.external_attr >> 16 & 0o111 else 0o644)


def run(root, env, log, command, interrupt=False):
    start = time.monotonic()
    interrupted = None
    print(log.name + ': running', flush=True)
    with log.open('w') as out:
        process = subprocess.Popen(command, cwd=root, env=env, stdout=out,
                                   stderr=subprocess.STDOUT, start_new_session=True)
        try:
            while process.poll() is None:
                objects = list((root / '.private/r6/espeak-build').rglob('*.o')) if interrupt else []
                if len(objects) >= 3:
                    os.killpg(process.pid, signal.SIGTERM)
                    process.wait(timeout=30)
                    objects = [p for p in objects if p.is_file()]
                    interrupted = {str(p.relative_to(root)): {
                        'sha256': sha(p), 'mtime_ns': p.stat().st_mtime_ns} for p in objects}
                    break
                if time.monotonic() - start > 1800:raise TimeoutError('30 minute command limit')
                time.sleep(.1 if interrupt else 1)
            code = process.wait()
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
    record = {'command': command, 'returncode': code,
              'elapsed_seconds': round(time.monotonic() - start, 3)}
    print(log.name + ': ' + str(code), flush=True)
    if interrupt:
        record['interrupted_objects'] = interrupted
        assert interrupted and code != 0, 'Native compilation was not interrupted'
        assert not (root / '.private/r6/espeak-installed.json').exists()
    elif code != 0:
        raise RuntimeError('Command failed; retain ' + str(log))
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--zip', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(('PIP_', 'PYTHON', 'VIRTUAL_ENV', 'ESPEAK_', 'NUMBA_'))}
    env.update(PATH='/usr/local/bin:/usr/bin:/bin', PIP_CONFIG_FILE='/dev/null',
               PIP_NO_CACHE_DIR='1', PIP_INDEX_URL='https://pypi.org/simple',
               PIP_DISABLE_PIP_VERSION_CHECK='1', LC_ALL='C.UTF-8')
    system_python = Path('/usr/bin/python3').resolve()
    baseline = sha(system_python)
    report = {'source_zip_sha256': sha(args.zip), 'os_release': Path('/etc/os-release').read_text(),
              'architecture': platform.machine(), 'system_python_sha256': baseline,
              'system_python_version': platform.python_version(),
              'pip_cache_enabled': False, 'pip_index': env['PIP_INDEX_URL'], 'cases': []}
    for label, name in CASES:
        root, logs = output / 'snapshots' / name, output / 'logs' / label
        logs.mkdir(parents=True)
        case = {'case': label, 'relative_path': name, 'commands': [], 'verdict': 'FAIL'}
        report['cases'].append(case)
        try:
            unpack(args.zip, root)
            original = {str(p.relative_to(root)): sha(p) for p in root.rglob('*') if p.is_file()}
            assert not any((root / x).exists() for x in ('.git', '.venv-gui', '.private'))
            inventory = json.loads((root / 'vendor/INVENTORY.json').read_text())
            payloads = [v['path'] for v in inventory if v['path'].endswith('.tar.gz') or v['path'].startswith('vendor/wheels/')]
            assert not any((root / p).exists() for p in payloads)
            case['initial_state'] = {'git': False, 'runtime_cache': False, 'venv': False,
                                     'omitted_payloads': len(payloads), 'source_files': len(original)}
            prior = None
            if label == 'github_repeated':
                prior = run(root, env, logs / 'interrupted.txt', ['./start_gui.sh', 'setup'], True)
                case['commands'].append(prior)
                source_stamp = sha(root / '.private/r6/espeak-source-ready.json')
            for command in ['setup', 'doctor', 'verify', 'test']:
                case['commands'].append(run(root, env, logs / (command + '.txt'), ['./start_gui.sh', command]))
                if command == 'setup' and prior:
                    kept = [name for name, v in prior['interrupted_objects'].items()
                            if (root / name).is_file() and sha(root / name) == v['sha256']
                            and (root / name).stat().st_mtime_ns == v['mtime_ns']]
                    case['resume'] = {'existing_objects_reused': len(kept),
                                      'source_receipt_unchanged': source_stamp == sha(root / '.private/r6/espeak-source-ready.json')}
                    assert kept and case['resume']['source_receipt_unchanged']
            for command in ['doctor', 'verify']:
                case[command] = json.loads((logs / (command + '.txt')).read_text())
            assert case['doctor']['receiver_isolation'] == 'ISOLATION_PASS'
            assert case['verify']['payload_mode'] == 'SOURCE_ONLY' and case['verify']['verdict'] == 'PASS'
            xml = root / '.private/gui/test-results.xml'
            # STATE is owned by the GUI; discover its existing result, without changing it.
            if not xml.exists():xml = next((root / '.private').rglob('test-results.xml'))
            (logs / 'tests.xml').write_bytes(xml.read_bytes())
            suites = ET.fromstring(xml.read_text())
            case['tests'] = {key: sum(int(s.get(key, 0)) for s in suites.iter('testsuite'))
                             for key in ['tests', 'failures', 'errors', 'skipped']}
            assert not any(case['tests'][k] for k in ('failures', 'errors', 'skipped'))
            lock = root / 'gui/requirements-hashed.lock'
            code = "import importlib.metadata,json;print(json.dumps({d.metadata['Name'].lower().replace('_','-'):d.version for d in importlib.metadata.distributions()}))"
            versions = json.loads(subprocess.check_output([str(root / '.venv-gui/bin/python'), '-c', code], env=env, text=True))
            pins = dict(line.split()[0].split('==') for line in lock.read_text().splitlines() if '==' in line and not line.startswith('#'))
            case['locked_dependencies'] = {'checked': len(pins), 'sha256': sha(lock),
                'mismatches': {n: versions.get(n.lower().replace('_', '-')) for n, v in pins.items()
                               if versions.get(n.lower().replace('_', '-')) != v}}
            assert not case['locked_dependencies']['mismatches']
            case['download_sha256'] = {p.name: sha(p) for p in (root / '.private/r6/downloads').glob('*.tar.gz')}
            case['partial_downloads'] = len(list((root / '.private/r6/downloads').glob('*.download')))
            case['espeak_installed_files'] = len(json.loads((root / '.private/r6/espeak-installed.json').read_text())['files'])
            case['source_files_unchanged'] = all((root / n).is_file() and sha(root / n) == h for n, h in original.items())
            assert case['source_files_unchanged'] and case['partial_downloads'] == 0
            case['verdict'] = 'PASS'
        except Exception as error:
            case['error'] = str(error)
        dump(output / 'qualification.json', report)
    report['system_python_unchanged'] = sha(system_python) == baseline
    report['verdict'] = 'PASS' if report['system_python_unchanged'] and all(c['verdict'] == 'PASS' for c in report['cases']) else 'FAIL'
    dump(output / 'qualification.json', report)
    print('PATH_INSTALLATION_QUALIFICATION=' + report['verdict'], flush=True)
    return report['verdict'] != 'PASS'


if __name__ == '__main__':
    raise SystemExit(main())
