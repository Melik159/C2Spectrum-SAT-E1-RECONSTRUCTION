"""Installer failures through real loopback HTTP, without upstream access."""
import collections
import hashlib
import http.server
import importlib.util
import io
import tarfile
import threading
import time
from pathlib import Path

import pytest


@pytest.fixture
def installer(tmp_path, monkeypatch):
    path = Path(__file__).resolve().parents[1] / 'tools/release/setup.py'
    spec = importlib.util.spec_from_file_location('setup_download_test', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.ROOT = tmp_path
    module.RETRY_DELAY = 0
    module.REQUEST_TIMEOUT = .1
    module.TRANSFER_TIMEOUT = 2
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode='w:gz') as archive:
        item = tarfile.TarInfo('python/version.txt')
        item.size = len(b'3.14.4')
        archive.addfile(item, io.BytesIO(b'3.14.4'))
    module.payload = buffer.getvalue()
    module.expected = hashlib.sha256(module.payload).hexdigest()
    module.name = 'python-3.14.4.tar.gz'
    module.cache = tmp_path / '.private/r6/downloads' / module.name
    module.bundled = tmp_path / 'vendor' / module.name
    return module


@pytest.fixture
def upstream(installer):
    calls = collections.Counter()

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            calls[self.path] += 1
            if self.path == '/slow':
                time.sleep(.3)
            code = 200
            if self.path in ('/403', '/404', '/503'):
                code = int(self.path[1:])
            if self.path == '/retry' and calls[self.path] == 1:
                code = 503
            if self.path == '/redirect':
                self.send_response(302)
                self.send_header('Location', '/ok')
                self.end_headers()
                return
            data = b'corrupt bytes' if self.path == '/bad' else installer.payload
            if self.path == '/empty':
                data = b''
            self.send_response(code)
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            try:
                if self.path == '/truncated':
                    self.wfile.write(data[:10])
                elif self.path == '/trickle':
                    for byte in data:
                        self.wfile.write(bytes([byte]))
                        self.wfile.flush()
                        time.sleep(.01)
                else:
                    self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f'http://127.0.0.1:{server.server_port}'

    def sources(*paths):
        installer.DOWNLOADS = {installer.name: (tuple(base + p for p in paths), installer.expected)}
        return calls

    try:
        yield sources
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.mark.parametrize('primary', ['/403', '/404', '/bad', '/empty'])
def test_bad_primary_falls_back_before_extracting(installer, upstream, primary, capsys):
    calls = upstream(primary, '/ok')
    target = installer.ROOT / 'runtime'
    installer.extract(installer.archive(installer.name, False), target)
    assert (target / 'python/version.txt').read_bytes() == b'3.14.4'
    assert installer.cache.read_bytes() == installer.payload
    assert calls == {primary: 1, '/ok': 1}
    assert not list(installer.cache.parent.glob('*.download'))
    output = capsys.readouterr().out
    assert 'FR:' in output and 'EN:' in output
    if primary in ('/403', '/404'):
        assert 'HTTP ' + primary[1:] in output
    else:
        assert 'SHA-256' in output


def test_retry_transient_failure_then_use_verified_cache(installer, upstream):
    calls = upstream('/retry', '/ok')
    result = installer.archive(installer.name, False)
    assert result == installer.cache
    assert installer.archive(installer.name, True) == result
    assert calls == {'/retry': 2}


@pytest.mark.parametrize('primary', ['/503', '/slow', '/truncated', '/trickle'])
def test_bounded_failures_then_fallback(installer, upstream, primary, capsys):
    if primary == '/trickle':
        installer.TRANSFER_TIMEOUT = .05
    calls = upstream(primary, '/ok')
    assert installer.archive(installer.name, False).read_bytes() == installer.payload
    assert calls == {primary: 2, '/ok': 1}
    assert not list(installer.cache.parent.glob('*.download'))
    if primary in ('/slow', '/trickle'):
        text = capsys.readouterr().out
        assert 'Délai' in text and 'timed out' in text


def test_redirect_preserves_verification(installer, upstream):
    calls = upstream('/redirect')
    assert installer.archive(installer.name, False).read_bytes() == installer.payload
    assert calls == {'/redirect': 1, '/ok': 1}


@pytest.mark.parametrize('paths', [('/403', '/503'), ('/bad', '/empty')])
def test_exhaustion_leaves_no_unverified_archive_or_extraction(installer, upstream, paths):
    calls = upstream(*paths)
    target = installer.ROOT / 'runtime'
    with pytest.raises(RuntimeError) as error:
        installer.extract(installer.archive(installer.name, False), target)
    assert not target.exists() and not installer.cache.exists()
    assert not list(installer.cache.parent.glob('*.download'))
    message = str(error.value)
    assert 'FR:' in message and 'EN:' in message
    assert 'Toutes les sources' in message and 'All sources failed' in message
    assert all(n <= 2 for n in calls.values())


@pytest.mark.parametrize('offline', [False, True])
def test_corrupt_existing_cache_deleted(installer, upstream, offline):
    calls = upstream('/ok')
    installer.cache.parent.mkdir(parents=True)
    installer.cache.write_bytes(b'previously corrupt download')
    installer.cache.with_suffix('.download').write_bytes(b'interrupted legacy download')
    if offline:
        with pytest.raises(RuntimeError, match='Verified offline archive missing'):
            installer.archive(installer.name, True)
        assert not installer.cache.exists() and not calls
    else:
        assert installer.archive(installer.name, False).read_bytes() == installer.payload
        assert calls == {'/ok': 1}
    assert not list(installer.cache.parent.glob('*.download'))


@pytest.mark.parametrize('valid', [False, True])
def test_bundled_archive_checked_even_offline(installer, upstream, valid):
    calls = upstream('/ok')
    installer.bundled.parent.mkdir()
    installer.bundled.write_bytes(installer.payload if valid else b'corrupt bundle')
    if valid:
        assert installer.archive(installer.name, True) == installer.bundled
    else:
        with pytest.raises(installer.ChecksumError, match='Extraction refused'):
            installer.archive(installer.name, True)
    assert not calls


def test_offline_missing_does_not_contact_network(installer, upstream):
    calls = upstream('/ok')
    with pytest.raises(RuntimeError, match='Archive hors ligne'):
        installer.archive(installer.name, True)
    assert not calls and not installer.cache.exists()


def test_interrupted_download_cleans_temporary_file(installer, upstream, monkeypatch):
    upstream('/ok')
    def interrupted(url, path):
        path.write_bytes(b'partial')
        raise KeyboardInterrupt
    monkeypatch.setattr(installer, 'download', interrupted)
    with pytest.raises(KeyboardInterrupt):
        installer.archive(installer.name, False)
    assert not installer.cache.exists()
    assert not list(installer.cache.parent.glob('*.download'))


def test_network_exception_is_bounded_and_reported(installer, upstream, monkeypatch):
    upstream('/a', '/b')
    calls = []
    def disconnected(request, timeout):
        calls.append((request.full_url, timeout))
        raise installer.urllib.error.URLError(ConnectionRefusedError('refused'))
    monkeypatch.setattr(installer.urllib.request, 'urlopen', disconnected)
    with pytest.raises(RuntimeError, match='All sources failed'):
        installer.archive(installer.name, False)
    assert len(calls) == 4
    assert all(timeout == installer.REQUEST_TIMEOUT for _, timeout in calls)
    assert not installer.cache.exists()
    assert not list(installer.cache.parent.glob('*.download'))
