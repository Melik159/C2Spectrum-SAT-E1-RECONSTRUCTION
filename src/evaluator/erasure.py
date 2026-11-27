"""Evaluator-only acceptance of HDLC units with explicit erased-octet masks."""
import re
from protocols.wire import hdlc_decode,pack_lsb

def valid_hdlc(data: bytes, erasures: bytes):
    if len(data)!=len(erasures):raise ValueError('one mask byte per data byte is required')
    bits=''.join(f'{b:08b}'[::-1] for b in data)
    positions=(m.start() for m in re.finditer('(?=01111110)',bits))
    previous=None;accepted=[]
    for end in positions:
        if previous is not None and end-previous-8>=24:
            # Include both delimiting flags: a reconstructed flag with an erased
            # original bit cannot establish an accepted frame boundary.
            if not any(erasures[previous//8:(end+8+7)//8]):
                wrapped=bits[previous:end+8]
                packets,_=hdlc_decode(pack_lsb([int(b) for b in wrapped]));accepted.extend(packets)
        previous=end
    return accepted
