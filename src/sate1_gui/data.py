"""Read-only, explicitly scoped access to synthetic evidence and derived views."""
from __future__ import annotations
import gzip, io, json, wave
from functools import lru_cache
from pathlib import Path
import numpy as np
from .common import ROOT, DATA, read_json, sha256

@lru_cache(maxsize=1)
def catalog():return read_json(DATA/'catalog.json')
def experiment(identifier):return next(x for x in catalog() if x['id']==identifier)
@lru_cache(maxsize=16)
def records(identifier):
    path=DATA/identifier/'services.json'
    return read_json(path) if path.exists() else {'ss7':[],'ip':[],'messages':[],'http':None}
@lru_cache(maxsize=40)
def arrays(relative):
    with np.load(ROOT/relative,allow_pickle=False) as z:return {k:z[k] for k in z.files}
def receiver_path(identifier,direction):
    item=experiment(identifier);return ROOT/item['receiver_e1'][direction]
def e1_window(identifier,direction,start=0.,seconds=.04):
    path=receiver_path(identifier,direction)
    opener=gzip.open if path.suffix=='.gz' else open
    with opener(path,'rb') as f:
        f.seek(int(start*8000)*32);raw=f.read(max(32,int(seconds*8000)*32))
    return np.frombuffer(raw[:len(raw)//32*32],np.uint8).reshape(-1,32)
def wav_data(path):
    with wave.open(str(path),'rb') as f:
        if f.getsampwidth()!=2:raise ValueError('pcm16_required')
        return f.getframerate(),np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,f.getnchannels())
def stereo_wav(a,b):
    rate,x=wav_data(a);other,y=wav_data(b)
    if rate!=other:raise ValueError('sample_rate_mismatch')
    values=np.zeros((max(len(x),len(y)),2),dtype='<i2');values[:len(x),0]=x[:,0];values[:len(y),1]=y[:,0]
    out=io.BytesIO()
    with wave.open(out,'wb') as f:f.setparams((2,2,rate,0,'NONE','not compressed'));f.writeframes(values.tobytes())
    return out.getvalue()
def allowed_capture(identifier,kind):
    """No arbitrary file path, URL, device or cryptographic secret is accepted."""
    if kind not in ('ss7','ip','ppp'):raise ValueError('unknown_capture')
    path=DATA/identifier/(kind+'.pcapng')
    if identifier not in {x['id'] for x in catalog()} or not path.is_file():raise ValueError('capture_unavailable')
    return path

def classifier_matrix():
    """Rebuild the frozen catalogue matrix from its labeled R3 observations."""
    labels=('BPSK','QPSK','8PSK','UNKNOWN')
    report=read_json(ROOT/'results/r3/8psk_analysis.json')
    matrix=np.zeros((len(labels),len(labels)),dtype=int)
    for row in report['confusion']['original']:
        matrix[labels.index(row['truth']),labels.index(row['prediction'])]=row['count']
    if not np.array_equal(matrix,arrays('figures/r4/classifier_limits.npz')['confusion']):
        raise ValueError('classifier_evidence_mismatch')
    return labels,matrix
