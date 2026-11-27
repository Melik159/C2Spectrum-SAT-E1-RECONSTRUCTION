import numpy as np
import pytest
from fec.core import *
from framing.burst import encode,decode
from modulation.qpsk import *
from protocols.wire import *
from protocols.ss7 import *
from channel.model import impair
from receiver.dsp import recover
from hypothesis import given,strategies as st

@given(st.binary(min_size=1,max_size=200))
def test_hdlc(data):
    assert hdlc_decode(hdlc_stream([data],400))[0]==[data]

def test_fcs_vector(): assert fcs(b'123456789')==0x906e

@pytest.mark.parametrize('errors',range(9))
def test_rs(errors):
    data=bytes(range(188)); coded=bytearray(rs_encode(data))
    for i in range(errors): coded[i*19]^=i+1
    got,count=rs_decode(coded); assert got==data and count==errors

def test_rs_overload():
    coded=bytearray(rs_encode(bytes(range(188))))
    for i in range(12): coded[i*11]^=77
    with pytest.raises(ReedSolomonError): rs_decode(coded)

def test_interleaver():
    data=np.random.default_rng(5).integers(0,256,2448,dtype=np.uint8).tobytes()
    assert interleave(interleave(data+bytes(2244)),True)[2244:]==data

@pytest.mark.parametrize('rate',list(PATTERNS))
def test_convolutional(rate):
    b=np.r_[np.random.default_rng(4).integers(0,2,2000,dtype=np.uint8),np.zeros(6,np.uint8)]
    c=puncture(conv_encode(b),rate)
    assert np.array_equal(viterbi(depuncture(1.-2*c,len(b),rate)),b)

def test_conv_independent_impulse():
    # Impulse responses are generator coefficients read low bit first.
    assert conv_encode(np.array([1,0,0,0,0,0,0],np.uint8)).tolist()==[1,1,0,1,0,0,1,1,1,1,1,0,1,1]

def test_burst():
    data=bytes(range(256))*40; bits,_=encode(data,3)
    seq,got,stats=decode(1.-2*bits); assert (seq,got)==(3,data)

@pytest.mark.parametrize('text,ucs,part',[('Hello 123',False,None),('Essai Ω',True,None),('abc',True,(1,2,1))])
def test_sms(text,ucs,part):
    tpdu=sms_submit(text,ucs,part); assert parse_sms(tpdu)['text']==text
    p=mtp2(mtp3(map_sms(tpdu),3)); assert parse_map(p)['text']==text

@pytest.mark.parametrize('p',[{}, {'cfo_hz':12000,'phase':.7},{'delay':7.5},{'esn0_db':15}])
def test_iq(p):
    data=bytes(range(256))*10; bits,_=encode(data,0); iq,_=modulate(bits)
    _,got,_=recover(impair(np.r_[iq,np.zeros(100,np.complex64)],seed=42,**p)); assert got==data
