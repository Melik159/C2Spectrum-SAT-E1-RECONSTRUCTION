"""Build deterministic candidate archives from a reviewed explicit allowlist."""
import argparse,gzip,hashlib,io,json,tarfile,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
TOP='C2Spectrum-SAT-E1-R6'

def paths():
 names=json.loads((ROOT/'evidence/r6/release_allowlist.json').read_text())['files']
 if len(names)!=len(set(names)):raise ValueError('Duplicate allowlist entry')
 for name in names:
  p=ROOT/name
  if p.is_symlink() or not p.resolve().is_relative_to(ROOT) or not p.is_file():raise ValueError('Invalid release member')
  if any(v in ('.git','.private','__pycache__','.venv-gui') for v in Path(name).parts):raise ValueError('Private release member')
 return sorted(names)

def main():
 a=argparse.ArgumentParser();a.add_argument('--output',type=Path,required=True);args=a.parse_args();dest=args.output.resolve()
 if dest.is_relative_to(ROOT):raise SystemExit('Archive output must be outside source tree')
 dest.mkdir(parents=True,exist_ok=True);names=paths();expected={}
 for line in (ROOT/'MANIFEST_SHA256.txt').read_text().splitlines():
  digest,name=line.split(maxsplit=1);expected[name]=digest
 for name in names:
  if name=='MANIFEST_SHA256.txt':continue
  if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=expected.get(name):raise SystemExit('Integrity mismatch: '+name)
 tarpath=dest/'C2Spectrum-SAT-E1-R6-linux-x86_64.tar.gz';zippath=dest/'C2Spectrum-SAT-E1-R6-windows-wsl2.zip'
 with tarpath.open('wb') as raw,gzip.GzipFile(filename='',fileobj=raw,mode='wb',mtime=0,compresslevel=6) as gz,tarfile.open(fileobj=gz,mode='w') as tf:
  for name in names:
   data=(ROOT/name).read_bytes();i=tarfile.TarInfo(TOP+'/'+name);i.size=len(data);i.mode=0o755 if name=='start_gui.sh' else 0o644;i.mtime=0;i.uid=i.gid=0;i.uname=i.gname='';tf.addfile(i,io.BytesIO(data))
 with zipfile.ZipFile(zippath,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
  for name in names:
   i=zipfile.ZipInfo(TOP+'/'+name,date_time=(2026,11,27,0,0,0));i.create_system=3;i.external_attr=((0o100755 if name=='start_gui.sh' else 0o100644)<<16);i.compress_type=zipfile.ZIP_DEFLATED;z.writestr(i,(ROOT/name).read_bytes())
 checks=[]
 for p in [tarpath,zippath]:
  actual={}
  if p.suffix=='.zip':
   with zipfile.ZipFile(p) as z:
    for n in z.namelist():actual[n.removeprefix(TOP+'/')]=hashlib.sha256(z.read(n)).hexdigest()
  else:
   with tarfile.open(p) as tf:
    for m in tf:
     if not m.isfile() or m.uid or m.gid or m.uname or m.gname:raise ValueError('Unexpected metadata')
     actual[m.name.removeprefix(TOP+'/')]=hashlib.sha256(tf.extractfile(m).read()).hexdigest()
  assert set(actual)==set(names)
  assert all(actual[n]==hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in names)
  checks.append({'file':p.name,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'members':len(actual),'payload_verified':True})
 (dest/'ARCHIVE_VERIFICATION.json').write_text(json.dumps(checks,indent=2));(dest/'SHA256SUMS').write_text(''.join(v['sha256']+'  '+v['file']+'\n' for v in checks));print(json.dumps(checks,indent=2))
if __name__=='__main__':main()
