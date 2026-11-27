from __future__ import annotations
import hashlib, json, os
from pathlib import Path
from datetime import datetime, timezone
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'gui' / 'data'
STATE = Path(os.environ.get('SATE1_GUI_STATE', str(ROOT / '.private/r6/state'))).resolve()
def sha256(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        while b:=f.read(1024*1024): h.update(b)
    return h.hexdigest()
def read_json(path):
    return json.loads(Path(path).read_text())
def write_json(path, value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2));temporary.replace(path)
def now():return datetime.now(timezone.utc).isoformat()
def version():return read_json(ROOT/'gui/engine_version.json')
class Translator:
    def __init__(self, language='FR'):self.language=language
    def __call__(self, fr, en):return fr if self.language=='FR' else en
