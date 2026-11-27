"""Receiver uses only IQ and public profile. No transmitter or evaluator imports."""
import numpy as np
from scipy.signal import fftconvolve,find_peaks
from modulation.qpsk import rrc,SPS,FS,PREAMBLE_BITS,mapping
from framing.burst import decode,N_BITS
from fec.core import PATTERNS
from numba import njit

@njit(cache=True)
def track(symbols,phase):
    out=np.empty_like(symbols); freq=0.
    for i in range(len(symbols)):
        z=symbols[i]*np.exp(-1j*phase); out[i]=z
        decision=(1 if z.real>=0 else -1)+1j*(1 if z.imag>=0 else -1)
        error=np.angle(z*decision.conjugate())
        freq+=.00005*error; phase+=freq+.025*error
    return out,freq

PRE=mapping(PREAMBLE_BITS)

def recover(x,rate='3/4'):
    x=np.asarray(x); h=rrc()
    # Fourth-power estimator on oversampled IQ, bounded public +/-100 kHz CFO search.
    nfft=2**int(np.ceil(np.log2(len(x))))
    spec=np.abs(np.fft.fft(x**4,nfft)); freq=np.fft.fftfreq(nfft,1/FS)
    mask=abs(freq)<400000
    peak=np.flatnonzero(mask)[np.argmax(spec[mask])]
    cfo=freq[peak]/4
    corrected=x*np.exp(-2j*np.pi*cfo*np.arange(len(x))/FS)
    mf=fftconvolve(corrected,h)
    # Search four fractional-sample phases; score against public synchronizing sequence.
    best=None
    for frac in (0,.25,.5,.75):
        grid=np.arange(len(mf)-1)+frac
        y=np.interp(grid,np.arange(len(mf)),mf.real)+1j*np.interp(grid,np.arange(len(mf)),mf.imag)
        template=np.zeros((len(PRE)-1)*SPS+1,complex); template[::SPS]=PRE
        cor=fftconvolve(y,np.conj(template[::-1]),mode='valid')
        # Preamble repeats produce sidelobes. Earliest largest complete-word correlation wins.
        idx=int(np.argmax(abs(cor))); score=float(abs(cor[idx]))
        if best is None or score>best[0]: best=(score,idx,frac,y)
    score,start,frac,y=best
    count=int(np.resize(np.array(PATTERNS[rate],bool),2*N_BITS).sum())
    symbols=y[start:start+SPS*(len(PRE)+count//2):SPS]
    if len(symbols)<len(PRE)+count//2: raise ValueError('truncated burst')
    # Initial pilot phase followed by decision-directed carrier tracking.
    intercept=np.angle(np.sum(symbols[:len(PRE)]*PRE.conj()))
    symbols,slope=track(symbols,intercept)
    gain=np.mean((symbols[:len(PRE)]*PRE.conj()).real)
    if gain<=0: raise ValueError('preamble gain')
    symbols/=gain
    data=symbols[len(PRE):]
    metrics=np.column_stack((data.real,data.imag)).ravel()
    seq,payload,stats=decode(metrics,rate)
    stats.pop('decoded_bits')
    stats.update({'cfo_estimate_hz':float(cfo+slope*FS/SPS/(2*np.pi)),
                  'timing_sample':float(start+frac),'preamble_evm':float(np.sqrt(np.mean(abs(symbols[:len(PRE)]-PRE)**2))),
                  'symbols':len(data)})
    return seq,payload,stats
