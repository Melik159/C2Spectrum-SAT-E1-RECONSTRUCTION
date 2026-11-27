import numpy as np
from scipy.signal import upfirdn
SPS=4
FS=8_000_000
RSYM=2_000_000
# Public fixed synchronizing word. It is not a transmitter secret or payload seed.
PREAMBLE_BITS=np.unpackbits(np.frombuffer(bytes.fromhex('d391c5a76e2b08f4')*4,np.uint8))

def mapping(bits):
    b=np.asarray(bits,dtype=float).reshape(-1,2)
    return ((1-2*b[:,0])+1j*(1-2*b[:,1]))/np.sqrt(2)

def rrc(beta=.35,sps=SPS,span=12):
    t=np.arange(-span*sps/2,span*sps/2+1)/sps; h=np.empty_like(t)
    for i,x in enumerate(t):
        if abs(x)<1e-12: h[i]=1+beta*(4/np.pi-1)
        elif abs(abs(x)-1/(4*beta))<1e-12:
            h[i]=beta/np.sqrt(2)*((1+2/np.pi)*np.sin(np.pi/(4*beta))+(1-2/np.pi)*np.cos(np.pi/(4*beta)))
        else: h[i]=(np.sin(np.pi*x*(1-beta))+4*beta*x*np.cos(np.pi*x*(1+beta)))/(np.pi*x*(1-(4*beta*x)**2))
    return h/np.linalg.norm(h)

def modulate(bits):
    symbols=np.r_[mapping(PREAMBLE_BITS),mapping(bits)]
    return upfirdn(rrc(),symbols,up=SPS).astype(np.complex64),symbols
