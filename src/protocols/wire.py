"""PCAPNG and RFC 1662 framing. Capture containers never enter E1."""
import struct

def fcs(data):
    c=0xffff
    for b in data:
        c^=b
        for _ in range(8): c=(c>>1)^ (0x8408 if c&1 else 0)
    return c^0xffff

def hdlc_frame(data):
    data+=struct.pack('<H',fcs(data)); bits=[]; ones=0
    for b in data:
        for k in range(8):
            bit=(b>>k)&1; bits.append(bit); ones=ones+1 if bit else 0
            if ones==5: bits.append(0); ones=0
    return [0,1,1,1,1,1,1,0]+bits+[0,1,1,1,1,1,1,0]

def pack_lsb(bits):
    bits=list(bits); bits += [0]*((-len(bits))%8)
    return bytes(sum(bits[i+k]<<k for k in range(8)) for i in range(0,len(bits),8))

def hdlc_stream(packets,capacity):
    bits=[]
    for p in packets: bits.extend(hdlc_frame(p))
    if len(bits)>capacity*8: raise ValueError('logical channel capacity exceeded')
    flag=[0,1,1,1,1,1,1,0]
    bits+=(flag*((capacity*8-len(bits)+7)//8))
    return pack_lsb(bits[:capacity*8])

def hdlc_decode(data):
    bits=''.join(f'{b:08b}'[::-1] for b in data); out=[]; invalid=0
    for frame in bits.split('01111110'):
        if len(frame)<24: continue
        raw=[]; ones=0; bad=False
        for bit in frame:
            if ones==5:
                if bit!='0': bad=True; break
                ones=0; continue
            raw.append(int(bit)); ones=ones+1 if bit=='1' else 0
        if bad or len(raw)%8: invalid+=1; continue
        p=pack_lsb(raw)
        if len(p)>=3 and fcs(p[:-2])==int.from_bytes(p[-2:],'little'): out.append(p[:-2])
        else: invalid+=1
    return out,invalid

def ppp(ip): return b'\xff\x03'+(b'\x00\x21' if ip[0]>>4==4 else b'\x00\x57')+ip

def write_pcapng(path, packets, linktype=101):
    def block(kind,body):
        body+=bytes((-len(body))%4); n=len(body)+12
        return struct.pack('<II',kind,n)+body+struct.pack('<I',n)
    with open(path,'wb') as f:
        f.write(block(0x0a0d0d0a,struct.pack('<IHHq',0x1a2b3c4d,1,0,-1)))
        f.write(block(1,struct.pack('<HHI',linktype,0,65535)))
        for i,item in enumerate(packets):
            t,p=item if isinstance(item,tuple) else (i*.001,item)
            stamp=int(t*1e6); f.write(block(6,struct.pack('<IIIII',0,stamp>>32,stamp&0xffffffff,len(p),len(p))+p))

def scheduled_stream(items,capacity,rate):
    """Items are (requested seconds, PDU); start at octet boundary after previous PDU."""
    buf=bytearray([0x7e])*capacity; end=0; actual=[]
    for t,p in sorted(items,key=lambda v:v[0]):
        start=max(end,int(round(t*rate/8))); bits=hdlc_frame(p)
        # Finish on byte boundary with the start of an idle flag, not zero fill.
        bits += ([0,1,1,1,1,1,1,0]*2)[:(-len(bits))%8]
        data=pack_lsb(bits)
        if start+len(data)>capacity: raise ValueError('scheduled channel capacity exceeded')
        buf[start:start+len(data)]=data; end=start+len(data)+1; actual.append((start*8/rate,p))
    return bytes(buf),actual

def timed_decode(data,rate):
    """Recover PDU timing from bit positions, no original timestamps required."""
    bits=''.join(f'{b:08b}'[::-1] for b in data); parts=bits.split('01111110'); pos=0; out=[]
    for part in parts:
        if len(part)>=24:
            packet,_=hdlc_decode(pack_lsb([0,1,1,1,1,1,1,0]+[int(b) for b in part]+[0,1,1,1,1,1,1,0]))
            if packet: out.append((max(0,pos-8)/rate,packet[0]))
        pos+=len(part)+8
    return out
