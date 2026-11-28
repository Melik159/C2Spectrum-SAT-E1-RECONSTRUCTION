import json,subprocess,sys,importlib.util
from pathlib import Path
import pytest
from sate1_gui.common import ROOT

def test_all_historical_test_sources_preserved():
 records=json.loads((ROOT/'evidence/r6/source_allowlist.json').read_text())
 import hashlib
 rows=[r for r in records if r['path'].startswith('tests/')]
 assert rows
 for row in rows:assert hashlib.sha256((ROOT/row['path']).read_bytes()).hexdigest()==row['source_sha256']

def test_official_light_surface_and_no_private_source_requirement():
 text=(ROOT/'src/sate1_gui/app.py').read_text()
 from sate1_gui.theme import tokens
 assert tokens(True).surface == '#1E2124' and tokens(False).surface == '#E8E8E5'
 assert 'appearance.apply(dark)' in text
 assert '#F3F3F1' not in text
 assert 'c2spectrum-internal' not in text

def test_public_isolation_adapter(tmp_path):
 import sys
 sys.path.insert(0,str(ROOT/'tools'))
 from isolate import command
 inbox=tmp_path/'inbox';inbox.mkdir();out=tmp_path/'out';out.mkdir()
 p=subprocess.run(command(inbox,out,probe=True),capture_output=True,text=True)
 assert p.returncode==0 and 'ISOLATION_PASS' in p.stdout

def test_installer_refuses_archive_traversal(tmp_path):
 import io,tarfile
 spec=importlib.util.spec_from_file_location('public_setup',ROOT/'tools/release/setup.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 archive=tmp_path/'bad.tar';target=tmp_path/'target'
 with tarfile.open(archive,'w') as tf:
  item=tarfile.TarInfo('../escape');item.size=1;tf.addfile(item,io.BytesIO(b'x'))
 with pytest.raises(RuntimeError,match='Unsafe archive path'):module.extract(archive,target)
 assert not (tmp_path/'escape').exists()

def test_windows_launcher_no_security_bypass():
 s=(ROOT/'Start-C2Spectrum.ps1').read_text()
 for forbidden in ['Set-ExecutionPolicy','-ExecutionPolicy Bypass','Disable-Windows','Set-MpPreference','wsl.exe --install']:
  assert forbidden not in s
 assert 'Read-Host' in s and 'WSL2' in s and 'NOT_TESTED' in s


@pytest.mark.parametrize('mode,expected', [('source',False),('complete',False),('partial',True),('corrupt',True)])
def test_integrity_source_checkout_and_offline_bundle(tmp_path,monkeypatch,capsys,mode,expected):
 import hashlib
 from sate1_gui import cli
 monkeypatch.setattr(cli,'ROOT',tmp_path)
 (tmp_path/'vendor').mkdir();(tmp_path/'evidence').mkdir()
 digest=hashlib.sha256(b'payload').hexdigest()
 inventory=[{'path':'vendor/a.tar.gz','sha256':digest},{'path':'vendor/b.tar.gz','sha256':digest}]
 (tmp_path/'vendor/INVENTORY.json').write_text(json.dumps(inventory))
 (tmp_path/'MANIFEST_SHA256.txt').write_text(''.join(digest+'  '+x['path']+'\n' for x in inventory))
 (tmp_path/'evidence/SCIENCE_SHA256.txt').write_text('')
 if mode!='source':(tmp_path/'vendor/a.tar.gz').write_bytes(b'payload')
 if mode in ('complete','corrupt'):(tmp_path/'vendor/b.tar.gz').write_bytes(b'wrong' if mode=='corrupt' else b'payload')
 assert cli.verify()==expected
 receipt=json.loads(capsys.readouterr().out)
 assert receipt['payload_mode']==('SOURCE_ONLY' if mode=='source' else 'OFFLINE_BUNDLE')
 assert receipt['omitted_upstream_payload_files']==(2 if mode=='source' else 0)
