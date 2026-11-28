"""Installer-only path quoting, integrity receipts and interrupted builds."""
import importlib.util
import json
import shutil
import subprocess
import tarfile
from pathlib import Path

import pytest


@pytest.fixture
def installer(tmp_path):
    spec = importlib.util.spec_from_file_location(
        'setup_paths_test', Path(__file__).resolve().parents[1] / 'tools/release/setup.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.ROOT = tmp_path
    return module


def cmake_source(root):
    """Small executable fixture with the same upstream custom-command forms."""
    (root / 'src').mkdir(parents=True)
    (root / 'cmake').mkdir()
    (root / 'CMakeLists.txt').write_text('''cmake_minimum_required(VERSION 3.16)
project(PathProbe NONE)
add_subdirectory(src)
include(cmake/data.cmake)
include(cmake/docs.cmake)
''')
    (root / 'src/CMakeLists.txt').write_text('''add_custom_target(
    speak-ng ALL
    COMMAND ${CMAKE_COMMAND} -E create_symlink target ${CMAKE_CURRENT_BINARY_DIR}/speak-ng
)
''')
    for filename, count in [('data.cmake', 4), ('docs.cmake', 2)]:
        text = ''
        for n in range(count):
            name = filename + str(n)
            text += f'''add_custom_command(
 OUTPUT "${{CMAKE_BINARY_DIR}}/{name}"
 COMMAND ${{CMAKE_COMMAND}} -E env "ESPEAK_DATA_PATH=${{CMAKE_BINARY_DIR}}" ${{CMAKE_COMMAND}} -E touch "${{CMAKE_BINARY_DIR}}/{name}"
)
add_custom_target(probe_{name} ALL DEPENDS "${{CMAKE_BINARY_DIR}}/{name}")
'''
        (root / 'cmake' / filename).write_text(text)
    (root / 'cmake/deps.cmake').write_text(
        '  set(HAVE_LIBSONIC ON)\nelse()\n  FetchContent_Declare')
    (root / 'untouched.c').write_text('/* synthesis input: must not change */\n')


@pytest.mark.parametrize('name', ['with spaces', 'with(parentheses)', 'étude-éàç',
                                    'repository-main (1) (1)/repository-main'])
def test_cmake_executes_quoted_targets(installer, tmp_path, name):
    if not shutil.which('cmake'):
        pytest.skip('CMake required; mandatory in Ubuntu path qualification')
    root = tmp_path / name
    source, build = root / 'source', root / 'build'
    cmake_source(source)
    original = (source / 'untouched.c').read_bytes()
    installer.patch_espeak_source(source)
    installer.patch_espeak_source(source)  # safe to retry the preparation
    for args in [['cmake', '-S', str(source), '-B', str(build)],
                 ['cmake', '--build', str(build), '-j', '2']]:
        subprocess.run(args, check=True, capture_output=True, timeout=60)
    assert (build / 'src/speak-ng').is_symlink()
    assert all((build / (name + str(n))).exists()
               for name, count in [('data.cmake', 4), ('docs.cmake', 2)]
               for n in range(count))
    assert (source / 'untouched.c').read_bytes() == original


def test_unknown_upstream_build_rules_rejected(installer, tmp_path):
    source = tmp_path / 'source'
    cmake_source(source)
    (source / 'src/CMakeLists.txt').write_text('unexpected upstream content')
    with pytest.raises(RuntimeError, match='Unexpected eSpeak CMake rule'):
        installer.patch_espeak_source(source)


def test_prepared_inputs_reused_and_tampering_restored(installer, tmp_path):
    source = tmp_path / 'upstream/espeak-ng-1.52.0'
    cmake_source(source)
    archive = tmp_path / 'vendor/espeak-ng-1.52.0-source.tar.gz'
    archive.parent.mkdir()
    with tarfile.open(archive, 'w:gz') as tf:
        tf.add(source, arcname=source.name)
    installer.DOWNLOADS[archive.name] = ((), installer.digest(archive))
    local = tmp_path / '.private/r6'
    local.mkdir(parents=True)
    prepared, identity = installer.prepare_espeak_source(local, True)
    input_file = prepared / 'untouched.c'
    first = input_file.stat().st_mtime_ns
    generated = prepared / 'compile_prog_log'
    generated.write_text('generated during compilation')
    installer.prepare_espeak_source(local, True)
    assert input_file.stat().st_mtime_ns == first
    input_file.write_text('damaged interrupted extraction')
    installer.prepare_espeak_source(local, True)
    assert input_file.read_bytes() == (source / 'untouched.c').read_bytes()
    receipt = json.loads((local / 'espeak-source-ready.json').read_text())
    assert 'compile_prog_log' not in receipt['files']
    archive.write_bytes(b'corrupt cache')
    with pytest.raises(installer.ChecksumError):
        installer.prepare_espeak_source(local, True)


@pytest.mark.parametrize('damage', ['missing', 'corrupt', 'traversal', 'identity'])
def test_completion_receipt_rejects_damage(installer, tmp_path, damage):
    root = tmp_path / 'installed';root.mkdir()
    f = root / 'voice';f.write_bytes(b'voice data')
    stamp = tmp_path / 'complete.json'
    record = {'identity': {'revision': 2}, 'files': {'voice': installer.digest(f)}}
    installer.write_receipt(stamp, record)
    assert installer.receipt_valid(stamp, root, record['identity'])
    if damage == 'missing':f.unlink()
    elif damage == 'corrupt':f.write_bytes(b'truncated')
    elif damage == 'traversal':
        record['files'] = {'../complete.json': installer.digest(stamp)}
        installer.write_receipt(stamp, record)
    else:
        record['identity'] = {'revision': 0}
        installer.write_receipt(stamp, record)
    assert not installer.receipt_valid(stamp, root, {'revision': 2})


def test_interrupted_build_never_publishes_completion(installer, tmp_path, monkeypatch):
    local = tmp_path / 'local';local.mkdir()
    binary = local / 'espeak/bin/espeak-ng'
    binary.parent.mkdir(parents=True);binary.write_bytes(b'partial installation')
    calls = []
    monkeypatch.setattr(installer, 'prepare_espeak_source', lambda *a: (local / 'source', {}))
    def run(args, **kwargs):
        calls.append(args)
        if '--build' in args:
            raise subprocess.CalledProcessError(2, args)
    monkeypatch.setattr(installer.subprocess, 'run', run)
    with pytest.raises(RuntimeError, match='Rerun ./start_gui.sh setup to resume'):
        installer.install_espeak(local, True)
    assert any('--build' in command for command in calls)
    assert not (local / 'espeak-installed.json').exists()


def test_completion_requires_working_voice_data(installer, tmp_path, monkeypatch):
    prefix = tmp_path / 'prefix'
    def run(args, **kwargs):
        if '--version' in args:
            return subprocess.CompletedProcess(args, 0, stdout='eSpeak NG 1.52.0')
        return subprocess.CompletedProcess(args, 0, stdout=b'not wave data')
    monkeypatch.setattr(installer.subprocess, 'run', run)
    with pytest.raises(RuntimeError, match='Invalid eSpeak synthesis: fr'):
        installer.check_espeak_runtime(prefix)
