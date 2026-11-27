import numpy as np

def multiplex(voices,signaling,ip,n):
    frames=np.full((n,32),0x55,np.uint8)
    frames[::2,0]=0x9b  # Si=1; FAS 0011011
    frames[1::2,0]=0xdf # Si=1; bit2=1; A=0; Sa=11111
    for ts,data in voices.items(): frames[:,ts]=np.frombuffer(data,np.uint8)[:n]
    frames[:,16]=np.frombuffer(signaling,np.uint8)
    frames[:,17:25]=np.frombuffer(ip,np.uint8).reshape(n,8)
    return frames.tobytes()

def synchronize(data):
    a=np.frombuffer(data,np.uint8)
    if len(a)<32*8: raise ValueError('too short')
    if np.all(a==255): raise ValueError('AIS')
    for offset in range(min(64,len(a)-256)):
        f=a[offset:offset+(len(a)-offset)//32*32].reshape(-1,32)
        good=(f[::2,0]&127)==27
        nfas=(f[1::2,0]&64)==64
        if len(good)>=4 and good[:4].all() and nfas[:4].all():
            return f,{'offset_bytes':offset,'fas_errors':int((~good).sum()),'rai_frames':int(((f[1::2,0]&32)>0).sum())}
    raise ValueError('frame alignment lost')
