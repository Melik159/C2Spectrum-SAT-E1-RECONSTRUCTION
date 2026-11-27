"""Explicit experimental framing; DVB-S component parameters, not DVB-S compliance."""
from collections import deque
import numpy as np
from numba import njit
from reedsolo import RSCodec, ReedSolomonError
RS = RSCodec(16, nsize=255, fcr=0, prim=0x11d, generator=2)
PATTERNS = {'1/2':[1,1], '2/3':[1,1,0,1], '3/4':[1,1,0,1,1,0],
            '5/6':[1,1,0,1,1,0,0,1,1,0], '7/8':[1,1,0,1,0,1,0,1,1,0,0,1,1,0]}

def scramble(data):
    """Experimental additive PN: bit 14 XOR bit 13; MSB first; reset 0x4a80."""
    bits = np.unpackbits(np.frombuffer(data, np.uint8))
    return np.packbits(_pn(bits)).tobytes()

@njit(cache=True)
def _pn(bits):
    out = bits.copy(); state=0x4a80
    for i in range(len(bits)):
        b=((state>>14)^(state>>13))&1
        out[i]^=b; state=((state<<1)|b)&0x7fff
    return out

def rs_encode(data):
    if len(data)%188: raise ValueError('RS payload must be a multiple of 188')
    return b''.join(bytes(RS.encode(data[i:i+188])) for i in range(0,len(data),188))

def rs_decode(data):
    if len(data)%204: raise ValueError('RS codeword length')
    out=bytearray(); corrections=0
    for i in range(0,len(data),204):
        msg, _, positions=RS.decode(data[i:i+204]); out.extend(msg); corrections+=len(positions)
    return bytes(out), corrections

def interleave(data, inverse=False):
    """Reset FIFOs to zero; caller supplies flush. Combined delay = 2244 bytes."""
    delays=[17*(11-j if inverse else j) for j in range(12)]
    queues=[deque([0]*n) for n in delays]; out=bytearray()
    for i,b in enumerate(data):
        q=queues[i%12]; q.append(b); out.append(q.popleft())
    return bytes(out)

@njit(cache=True)
def conv_encode(bits):
    out=np.empty(2*len(bits),np.uint8); state=0
    for i,b in enumerate(bits):
        reg=(state<<1)|int(b)
        for k,g in enumerate((0o171,0o133)):
            x=reg&g; p=0
            while x: p^=x&1; x>>=1
            out[2*i+k]=p
        state=reg&63
    return out

def puncture(bits, rate='3/4'):
    return bits[np.resize(np.array(PATTERNS[rate],bool),len(bits))]

def depuncture(metrics,n,rate='3/4'):
    mask=np.resize(np.array(PATTERNS[rate],bool),2*n)
    if len(metrics)!=mask.sum(): raise ValueError('punctured length')
    out=np.zeros(2*n); out[mask]=metrics; return out

@njit(cache=True)
def viterbi(llr, terminated=True):
    """Positive metric means zero. Exact full traceback for bounded bursts."""
    n=len(llr)//2; path=np.empty((n,64),np.uint8)
    metric=np.full(64,-1e30); metric[0]=0
    signs=np.empty((64,2,2))
    for s in range(64):
        for which in range(2):
            prev=(s>>1)+32*which; reg=(prev<<1)|(s&1)
            for k,g in enumerate((0o171,0o133)):
                x=reg&g; p=0
                while x: p^=x&1; x>>=1
                signs[s,which,k]=1-2*p
    for t in range(n):
        new=np.empty(64)
        for s in range(64):
            a=s>>1; b=a+32
            ma=metric[a]+signs[s,0,0]*llr[2*t]+signs[s,0,1]*llr[2*t+1]
            mb=metric[b]+signs[s,1,0]*llr[2*t]+signs[s,1,1]*llr[2*t+1]
            if ma>=mb: new[s]=ma; path[t,s]=a
            else: new[s]=mb; path[t,s]=b
        metric=new
    state=0 if terminated else np.argmax(metric); out=np.empty(n,np.uint8)
    for t in range(n-1,-1,-1):
        out[t]=state&1; state=path[t,state]
    return out
