from evaluator.erasure import valid_hdlc
from protocols.wire import hdlc_stream

def test_erased_original_zero_is_not_accepted():
    wire=hdlc_stream([b'\x00'*32],50)
    assert valid_hdlc(wire,bytes(len(wire)))==[b'\x00'*32]
    mask=bytearray(len(wire));mask[10]=1
    assert wire[10]==0
    assert valid_hdlc(wire,bytes(mask))==[]

def test_erased_idle_does_not_discard_intact_unit():
    wire=hdlc_stream([b'payload'],40)
    mask=bytearray(len(wire));mask[-1]=1
    assert valid_hdlc(wire,bytes(mask))==[b'payload']
