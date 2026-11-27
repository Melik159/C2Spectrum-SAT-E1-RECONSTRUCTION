import numpy as np
from framing.burst import encode
from modulation.qpsk import modulate
from channel.model import impair
from receiver.streaming_iq import Carrier,E1State,HDLC,BURST_SAMPLES
from scenario.streaming import build_scenario,iter_e1
from protocols.wire import hdlc_stream

def test_r3_carrier_carries_frequency():
    rx=Carrier()
    for i in range(3):
        payload=bytes(range(256))*40;coded,_=encode(payload,i);iq,_=modulate(coded);iq=np.pad(iq,(0,BURST_SAMPLES-len(iq)))
        y=impair(iq,i,cfo_hz=5000,phase=.4+i*2.3,delay=3.25,esn0_db=12)
        seq,got,stats=rx.recover(y);assert seq==i and got==payload
    assert rx.bursts==3 and abs(rx.cfo-5000)<1000

def test_r3_crc_crosses_burst_boundary():
    data=b''.join(f.tobytes() for f in iter_e1(build_scenario(1),'ab'))
    rx=E1State()
    for i in range(0,len(data),12000):rx.feed(data[i:i+12000])
    assert rx.frames==8000 and rx.crc_checks==999 and rx.crc_errors==0 and rx.fas_errors==0

def test_r3_hdlc_split_every_byte():
    data=hdlc_stream([b'frame'*100],700);rx=HDLC();packets=[]
    for b in data:packets+=rx.feed(bytes([b]))
    assert packets==[b'frame'*100]
