"""Service export derived only from new receiver output, in bounded E1 blocks."""
import audioop, wave
import numpy as np
from scapy.all import IP,IPv6,TCP
from scenario.streaming import StreamingHDLCDecoder
from protocols.validate import parse_stack
from protocols.wire import write_pcapng
from .common import write_json,sha256

def export(e1,out,direction,has_gaps=False):
    ss7=StreamingHDLCDecoder(64000);ip=StreamingHDLCDecoder(512000);signals=[];pdus=[];ppps=[];events=[];http=[]
    files=[]
    for ts in range(1,9):
        f=wave.open(str(out/f'{direction}_ts{ts}.wav'),'wb');f.setparams((1,2,8000,0,'NONE','not compressed'));files.append(f)
    try:
        with e1.open('rb') as f:
            while raw:=f.read(8000*32):
                a=np.frombuffer(raw,np.uint8).reshape(-1,32)
                for i,w in enumerate(files):w.writeframes(audioop.alaw2lin(a[:,i+1].tobytes(),2))
                signals.extend(ss7.feed(a[:,16].tobytes()));ppps.extend(ip.feed(a[:,17:25].tobytes()))
    finally:
        for f in files:f.close()
    for t,b in signals:
        try:events.append(dict(parse_stack(b),time=t,direction=direction))
        except ValueError:events.append(dict(time=t,direction=direction,unparsed=True))
    for t,b in ppps:
        if b[:4] not in (b'\xff\x03\x00\x21',b'\xff\x03\x00\x57'):continue
        b=b[4:];pdus.append((t,b))
        try:
            p=IP(b) if b[0]>>4==4 else IPv6(b)
            if TCP in p and p[TCP].sport==80 and bytes(p[TCP].payload):http.append((p[TCP].seq,bytes(p[TCP].payload)))
        except Exception:continue
    for kind,packets,link in [('ss7',signals,140),('ppp',ppps,9),('ip',pdus,101)]:write_pcapng(out/f'{direction}_{kind}.pcapng',packets,link)
    body=b''.join(b for seq,b in sorted(set(http))).partition(b'\r\n\r\n')[2]
    if body:(out/f'{direction}_http.bin').write_bytes(body)
    report={'direction':direction,'receiver_only':True,'timestamps_valid':not has_gaps,'time_convention':'relative to surviving E1 bytes; gaps are not reconstructed','ss7':events,'sms_segments':[e for e in events if 'sms'in e],'ip_packets':len(pdus),'http_bytes':len(body),'http_sha256':sha256(out/f'{direction}_http.bin') if body else None,'tls_secrets_available':False}
    write_json(out/f'{direction}_services.json',report)
    return {k:v for k,v in report.items() if k not in ('ss7','sms_segments')}
