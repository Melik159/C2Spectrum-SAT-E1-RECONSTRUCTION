import audioop, wave
import numpy as np

def generate(n,channel=1,direction=0,active_intervals=None):
    t=np.arange(n)/8000; active=((t%0.4)>.08)&((t%0.4)<.32)
    # Artificial voiced harmonic sound, not a recording or speech identity.
    f=110+channel*17+direction*5
    x=active*(.20*np.sin(2*np.pi*f*t)+.08*np.sin(4*np.pi*f*t)+.04*np.sin(6*np.pi*f*t))
    tone=t<.06
    x+=tone*.12*(np.sin(2*np.pi*697*t)+np.sin(2*np.pi*1209*t))
    if channel==7: x=.2*np.sin(2*np.pi*440*t)*(t%1<.4)
    if channel==8: x=.2*np.sin(2*np.pi*425*t)*(t%1<.5)
    if active_intervals is not None:
        permitted=np.zeros(n,dtype=bool)
        for start,end in active_intervals: permitted|=(t>=start)&(t<end)
        x*=permitted
    pcm=(x*32767).astype('<i2').tobytes()
    return pcm,audioop.lin2alaw(pcm,2)

def write_wav(path,pcm):
    with wave.open(str(path),'wb') as f: f.setparams((1,2,8000,0,'NONE','not compressed')); f.writeframes(pcm)
