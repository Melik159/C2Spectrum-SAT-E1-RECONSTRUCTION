"""Inspect release payloads and embedded metadata without printing matched values."""
import argparse,hashlib,io,json,re,subprocess,tarfile,zipfile,gzip
from pathlib import Path
PATTERNS={
 'personal_absolute_path':re.compile(rb'/(?:'+b'home'+rb'|Users)/[A-Za-z0-9_.-]+/'),
 'private_key':re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----'),
 'access_token':re.compile(rb'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|AKIA[0-9A-Z]{16})\b'),
 'infrastructure_host':re.compile(rb'\bvps-[a-z0-9]+(?:-[a-z0-9]+)+\b'),
 'tls_keylog':re.compile(rb'(?m)^(?:CLIENT_RANDOM|CLIENT_HANDSHAKE_TRAFFIC_SECRET|SERVER_TRAFFIC_SECRET_0) [0-9a-fA-F]{32,}')}

def main():
 parser=argparse.ArgumentParser();parser.add_argument('root',type=Path);parser.add_argument('--output',type=Path,required=True);a=parser.parse_args();root=a.root.resolve();findings=[];counts={};inspected=0;failures=[]
 def inspect(data,name,kind,depth=0):
  nonlocal inspected
  inspected+=1;counts[kind]=counts.get(kind,0)+1
  for label,pattern in PATTERNS.items():
   if pattern.search(data):findings.append({'file':name,'category':label,'layer':kind})
  # Arrays/ODT/notebooks/images can hide information in compressed metadata.
  if depth>3:return
  if data.startswith(b'PK\x03\x04'):
   try:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
     for info in z.infolist():
      if info.file_size>200_000_000:failures.append({'file':name,'reason':'oversize nested member'});continue
      inspect(info.filename.encode()+b'\n'+info.comment,name,'zip_member_name',depth+1)
      if not info.is_dir():inspect(z.read(info),name+'!'+info.filename,'zip_content',depth+1)
   except (ValueError,zipfile.BadZipFile) as e:failures.append({'file':name,'reason':type(e).__name__})
  elif data.startswith(b'\x1f\x8b'):
   try:
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as f:
     while chunk:=f.read(1024*1024):inspect(chunk,name,'gzip_content',depth+1)
   except Exception as e:failures.append({'file':name,'reason':type(e).__name__})
  elif data.startswith(b'%PDF'):
   # pdftotext plus pdfinfo expose compressed document metadata and rendered text.
   for cmd,kind2 in [(['pdfinfo','-'],'pdf_metadata'),(['pdftotext','-','-'],'pdf_text')]:
    p=subprocess.run(cmd,input=data,capture_output=True)
    if p.returncode:failures.append({'file':name,'reason':kind2+' extraction failed'})
    else:inspect(p.stdout,name,kind2,depth+1)
  elif data.startswith(b'\x89PNG'):
   import struct,zlib
   off=8
   while off+12<=len(data):
    size=int.from_bytes(data[off:off+4],'big');typ=data[off+4:off+8];value=data[off+8:off+8+size]
    if typ==b'zTXt':
     try:inspect(zlib.decompress(value.split(b'\0',1)[1][1:]),name,'png_text',depth+1)
     except Exception:failures.append({'file':name,'reason':'PNG text decode failed'})
    elif typ in (b'tEXt',b'iTXt',b'eXIf'):inspect(value,name,'png_metadata',depth+1)
    off+=size+12
 for p in sorted(root.rglob('*')):
  rel=p.relative_to(root)
  if any(part in ('.git','.private','.venv-gui','__pycache__','.pytest_cache','.hypothesis','vendor') for part in rel.parts):continue
  if p.resolve()==a.output.resolve() or not p.is_file():continue
  if p.is_symlink():failures.append({'file':str(rel),'reason':'symlink in release payload'});continue
  inspect(p.read_bytes(),str(rel),'file')
 result={'scope':'Project payload and recursively decoded metadata; vendor distributions inventoried separately, not rewritten','verdict':'PASS' if not findings and not failures else 'FAIL','inspections':inspected,'layers':counts,'findings':findings,'inspection_failures':failures,'limitations':['Pattern and metadata inspection is not a proof against every possible covert encoding.','Synthetic protocol/application identifiers and public certificate handshakes are intentionally retained.']}
 a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2));print(json.dumps({'verdict':result['verdict'],'findings':len(findings),'inspection_failures':len(failures)}));return int(result['verdict']!='PASS')
if __name__=='__main__':raise SystemExit(main())
