import numpy as np
from scipy.ndimage import map_coordinates
from modulation.qpsk import FS,SPS
PROFILES={
'CHANNEL_00_CLEAN':{},
'CHANNEL_01_AWGN':{'esn0_db':10},
'CHANNEL_02_FREQUENCY_OFFSET':{'cfo_hz':12000,'phase':.7},
'CHANNEL_03_TIMING_OFFSET':{'delay':7.5},
'CHANNEL_04_PHASE_NOISE':{'phase_noise':.0002},
'CHANNEL_05_BURST_ERRORS':{'burst_fraction':.002},
'CHANNEL_06_COMBINED':{'esn0_db':12,'cfo_hz':5000,'phase':.4,'delay':3.25,'iq_gain':.02,'dc':.002},
'CHANNEL_07_LIMIT_CONDITIONS':{'esn0_db':-3,'cfo_hz':50000,'clock_ppm':100,'phase_noise':.005}}

def impair(x,seed=0,**p):
    rng=np.random.default_rng(seed); y=np.asarray(x,dtype=np.complex128).copy(); n=len(y)
    coord=(np.arange(n)-p.get('delay',0))*(1+p.get('clock_ppm',0)*1e-6)
    if p.get('delay',0) or p.get('clock_ppm',0):
        y=map_coordinates(y.real,[coord],order=3,mode='constant')+1j*map_coordinates(y.imag,[coord],order=3,mode='constant')
    phase=p.get('phase',0)+2*np.pi*p.get('cfo_hz',0)*np.arange(n)/FS
    if p.get('phase_noise',0): phase=phase+np.cumsum(rng.normal(0,p['phase_noise'],n))
    y*=np.exp(1j*phase)
    y=(1+p.get('iq_gain',0))*y.real+1j*(1-p.get('iq_gain',0))*y.imag+p.get('dc',0)
    y*=p.get('amplitude',1)*10**(-p.get('attenuation_db',0)/20)
    if p.get('amplitude_ripple',0): y*=1+p['amplitude_ripple']*np.sin(2*np.pi*np.arange(n)/n)
    if p.get('nonlinearity',0): y=y/(1+p['nonlinearity']*abs(y)**2)
    if p.get('interference',0): y+=p['interference']*np.exp(2j*np.pi*.13*np.arange(n))
    if p.get('burst_fraction',0):
        start=n//2; size=int(n*p['burst_fraction']); y[start:start+size]=0
    # Unit-energy pulses: Es=1, E|complex noise|^2=N0 (not signal sample power).
    if 'esn0_db' in p:
        sigma=np.sqrt(10**(-p['esn0_db']/10)/2)
        y+=sigma*(rng.normal(size=n)+1j*rng.normal(size=n))
    return y.astype(np.complex64)
