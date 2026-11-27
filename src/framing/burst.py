import struct, zlib
import numpy as np
from fec.core import scramble,rs_encode,rs_decode,interleave,conv_encode,puncture,depuncture,viterbi
PACKETS=64
PAYLOAD=12000
DELAY=2244
IN_BYTES=PACKETS*204+DELAY
N_BITS=IN_BYTES*8+6
HEADER=struct.Struct('>8sIII12x')
MAGIC=b'SATE1B01'

def encode(payload,seq,rate='3/4'):
    if len(payload)>PAYLOAD: raise ValueError('oversize')
    frame=HEADER.pack(MAGIC,seq,len(payload),zlib.crc32(payload))+payload.ljust(PAYLOAD,b'\x00')
    scrambled=scramble(frame); rs=rs_encode(scrambled)
    intl=interleave(rs+bytes(DELAY))
    bits=np.r_[np.unpackbits(np.frombuffer(intl,np.uint8)),np.zeros(6,np.uint8)]
    conv=conv_encode(bits); coded=puncture(conv,rate)
    return coded,{'TRANSPORT_FRAMED':frame,'SCRAMBLED':scrambled,'RS_CODED':rs,'INTERLEAVED':intl,'CONVOLUTIONAL_CODED':conv,'PUNCTURED':coded}

def decode(metrics,rate='3/4',hard=False):
    if hard: metrics=np.where(metrics>=0,1.,-1.)
    decoded=viterbi(depuncture(metrics,N_BITS,rate))[:-6]
    intl=np.packbits(decoded).tobytes()
    rs=interleave(intl,True)[DELAY:DELAY+PACKETS*204]
    scrambled, corrections=rs_decode(rs)
    frame=scramble(scrambled); magic,seq,n,crc=HEADER.unpack(frame[:32])
    if magic!=MAGIC or n>PAYLOAD: raise ValueError('transport header')
    data=frame[32:32+n]
    if zlib.crc32(data)!=crc: raise ValueError('transport CRC32')
    return seq,data,{'rs_corrections':corrections,'decoded_bits':decoded}
