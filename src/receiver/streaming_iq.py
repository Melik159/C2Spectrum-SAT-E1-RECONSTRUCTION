"""Stateful block ingress for the unchanged experimental B air format.

I/O block boundaries are arbitrary, while pilot/trellis resets are intentional
transmitted burst boundaries. Frequency estimate, sequence, E1 CRC and HDLC
state survive I/O blocks and bursts. No generator/evaluator imports.
"""
import hashlib,json,resource,struct,sys,time
from pathlib import Path
import numpy as np
from scipy.signal import fftconvolve,correlate
from modulation.qpsk import rrc,FS,SPS
from receiver.dsp import PRE,track
from framing.burst import decode,N_BITS
from fec.core import PATTERNS
from e1.g704 import crc4_smf,received_crc,crc4_blocks,received_crc_blocks
from protocols.wire import hdlc_decode,pack_lsb

BURST_SAMPLES=375000

class Carrier:
    def __init__(self):self.cfo=None;self.bursts=0
    def recover(self,x):
        if self.cfo is None:
            n=2**int(np.ceil(np.log2(len(x))));f=np.fft.fftfreq(n,1/FS);power=abs(np.fft.fft(x**4,n));allowed=np.flatnonzero(abs(f)<400000);self.cfo=float(f[allowed[np.argmax(power[allowed])]]/4)
        y=fftconvolve(x*np.exp(-2j*np.pi*self.cfo*np.arange(len(x))/FS),rrc())
        # Public timing bound: first pilot starts within 128 samples of the RRC delay.
        template=np.zeros((len(PRE)-1)*4+1,complex);template[::4]=PRE
        best=None
        for frac in (0,.25,.5,.75):
            grid=np.arange(1024)+frac
            pilot=np.interp(grid,np.arange(len(y)),y.real)+1j*np.interp(grid,np.arange(len(y)),y.imag)
            corr=correlate(pilot,template,mode='valid',method='direct')[:177]
            start=int(np.argmax(abs(corr)));score=float(abs(corr[start]))
            if best is None or score>best[0]:best=(score,start,frac)
        _,start,frac=best
        count=int(np.resize(np.array(PATTERNS['3/4'],bool),2*N_BITS).sum())
        grid=start+frac+4*np.arange(len(PRE)+count//2)
        symbols=np.interp(grid,np.arange(len(y)),y.real)+1j*np.interp(grid,np.arange(len(y)),y.imag)
        phase=np.angle(np.sum(symbols[:len(PRE)]*PRE.conj()));symbols,slope=track(symbols,phase)
        gain=np.mean((symbols[:len(PRE)]*PRE.conj()).real)
        if gain<=0:raise ValueError('pilot gain')
        symbols/=gain;metrics=np.column_stack((symbols[len(PRE):].real,symbols[len(PRE):].imag)).ravel()
        seq,data,stat=decode(metrics);stat.pop('decoded_bits')
        self.cfo+=float(slope*FS/4/(2*np.pi));self.bursts+=1
        return seq,data,dict(stat,cfo_hz=self.cfo,timing_sample=start+frac,preamble_evm=float(np.sqrt(np.mean(abs(symbols[:len(PRE)]-PRE)**2))))

class HDLC:
    def __init__(self):self.tail='';self.invalid=0
    def feed(self,data):
        # Persistent bounded partial frame; skip octet idle runs without bit-expanding them.
        if not self.tail and data and all(b==0x7e for b in data):return []
        bits=self.tail+''.join(f'{b:08b}'[::-1] for b in data)
        chunks=bits.split('01111110');self.tail=chunks[-1];out=[]
        for segment in chunks[:-1]:
            if len(segment)>=24:
                p,bad=hdlc_decode(pack_lsb([0,1,1,1,1,1,1,0]+[int(b) for b in segment]+[0,1,1,1,1,1,1,0]));out+=p;self.invalid+=bad
        if len(self.tail)>20000:self.tail='';self.invalid+=1
        return out

class E1State:
    def __init__(self):
        self.tail=b'';self.previous=None;self.crc_errors=0;self.crc_checks=0;self.fas_errors=0;self.frames=0
        self.ss7=HDLC();self.ip=HDLC();self.packets={'ss7':[],'ppp':[]}
    def feed(self,data):
        frames=np.frombuffer(data,np.uint8).reshape(-1,32);start=self.frames
        for i,b in enumerate(frames[:,0]):
            if (start+i)%2==0:self.fas_errors+=int((int(b)&127)!=27)
            else:self.fas_errors+=int(not(int(b)&64))
        self.frames+=len(frames)
        self.packets['ss7']+=self.ss7.feed(frames[:,16].tobytes());self.packets['ppp']+=self.ip.feed(frames[:,17:25].tobytes())
        stream=self.tail+data;n=(len(stream)//256)*256
        if n:
            blocks=np.frombuffer(stream[:n],np.uint8).reshape(-1,32)
            words=crc4_blocks(blocks);received=received_crc_blocks(blocks)
            prior=np.r_[0 if self.previous is None else self.previous,words[:-1]]
            skip=1 if self.previous is None else 0
            self.crc_checks+=len(words)-skip;self.crc_errors+=int(np.count_nonzero(received[skip:]!=prior[skip:]))
            self.previous=int(words[-1])
        self.tail=stream[n:]

def run(out):
    out.mkdir(parents=True,exist_ok=True);carrier=Carrier();e1=E1State();buffer=bytearray();stats=[];seq_expected=0
    wall=time.perf_counter();cpu=time.process_time();digest=hashlib.sha256()
    with (out/'reconstructed_e1.bin').open('wb') as target:
        while chunk:=sys.stdin.buffer.read1(65536):
            buffer.extend(chunk)
            while len(buffer)>=BURST_SAMPLES*8:
                raw=bytes(buffer[:BURST_SAMPLES*8]);del buffer[:BURST_SAMPLES*8];digest.update(raw)
                try:
                    seq,data,stat=carrier.recover(np.frombuffer(raw,dtype='<c8'))
                    if seq!=seq_expected:raise ValueError('sequence gap')
                    e1.feed(data);target.write(data);stat.update(ok=True,sequence=seq)
                except Exception as exc:
                    data=b'';stat={'ok':False,'sequence':seq_expected,'error':str(exc)};carrier.cfo=None
                seq_expected+=1;stats.append(stat);encoded=json.dumps(stat).encode()
                sys.stdout.buffer.write(struct.pack('<II',len(data),len(encoded))+data+encoded);sys.stdout.buffer.flush()
    (out/'packets.json').write_text(json.dumps({k:[p.hex() for p in v] for k,v in e1.packets.items()}))
    (out/'receiver.json').write_text(json.dumps({'bursts':stats,'incomplete_samples_bytes':len(buffer),'crc_checks':e1.crc_checks,'crc_errors':e1.crc_errors,'fas_errors':e1.fas_errors,'frames':e1.frames,'invalid_hdlc':e1.ss7.invalid+e1.ip.invalid,'cpu_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-wall,'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'iq_sha256':digest.hexdigest(),'state_scope':'I/O assembly, carrier estimate, sequence, CRC-4 prior SMF, HDLC tails; intentional air-burst trellis reset'},indent=2))
if __name__=='__main__':run(Path('/output'))
