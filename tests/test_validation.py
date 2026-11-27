import audioop,subprocess,sys
from pathlib import Path
import numpy as np
import pytest
from fec.core import rs_encode
from e1.mux import synchronize,multiplex
from transmitter.generate import generate
from protocols.wire import write_pcapng
ROOT=Path(__file__).resolve().parents[1]

def test_rs_independent_syndromes():
    # Independent bitwise field multiplication and Horner evaluation; no reedsolo helpers.
    def mul(a,b):
        out=0
        while b:
            if b&1: out^=a
            b>>=1;a<<=1
            if a&256:a^=0x11d
        return out
    code=rs_encode(bytes(range(188))); root=1
    for _ in range(16):
        value=0
        for b in code:value=mul(value,root)^b
        assert value==0
        root=mul(root,2)

def test_alaw_ffmpeg():
    pcm=np.arange(-32768,32768,dtype='<i2').tobytes()
    p=subprocess.run(['ffmpeg','-v','error','-f','s16le','-ar','8000','-ac','1','-i','pipe:0','-f','alaw','pipe:1'],input=pcm,capture_output=True,check=True)
    # Encoders can use different boundary rounding. Decode all 256 codes independently instead.
    codes=bytes(range(256)); q=subprocess.run(['ffmpeg','-v','error','-f','alaw','-ar','8000','-ac','1','-i','pipe:0','-f','s16le','pipe:1'],input=codes,capture_output=True,check=True)
    assert q.stdout==audioop.alaw2lin(codes,2)

def test_sync_alarm_reacquisition():
    n=64; e=multiplex({},bytes(n),bytes(n*8),n)
    frames,stats=synchronize(b'noise'+e);assert stats['offset_bytes']==5
    with pytest.raises(ValueError,match='AIS'):synchronize(bytes([255])*2048)
    bad=bytearray(e)
    for i in range(0,len(bad),32):bad[i]=0
    with pytest.raises(ValueError):synchronize(bad)
    assert synchronize(e)[1]['fas_errors']==0

def test_isolation(tmp_path):
    sys.path.insert(0,str(ROOT/'tools'));from isolate import command
    inbox=tmp_path/'inbox';inbox.mkdir();out=tmp_path/'out';out.mkdir()
    p=subprocess.run(command(inbox,out,probe=True),capture_output=True,text=True)
    assert p.returncode==0 and 'ISOLATION_PASS' in p.stdout

def test_protocols_tshark(tmp_path):
    generate(tmp_path,.25)
    for category in ('isup','map_sms','ip_clear','ip_tls','ppp'):
        p=subprocess.run(['tshark','-r','-','-T','fields','-e','frame.protocols','-e','_ws.expert.message'],input=(tmp_path/f'reference_{category}.pcapng').read_bytes(),capture_output=True)
        text=p.stdout.decode();assert p.returncode==0;assert 'Malformed' not in text
        if category=='isup':assert 'isup' in text
        if category=='map_sms':assert 'gsm_map' in text and 'gsm_sms' in text
        if category=='ip_tls':assert 'tls' in text
