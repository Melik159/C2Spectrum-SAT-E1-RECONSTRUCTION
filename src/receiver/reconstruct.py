import audioop,csv,json
from pathlib import Path
import numpy as np
from receiver.dsp import recover
from e1.mux import synchronize
from protocols.wire import hdlc_decode,write_pcapng,timed_decode
from protocols.ss7 import parse_isup,parse_map
from services.voice import write_wav

def services(e1,out,label):
    frames,stats=synchronize(e1); calls=[]; sms=[]
    for ts in range(1,9):
        alaw=frames[:,ts].tobytes(); (out/f'voice_{label}_{ts}.alaw').write_bytes(alaw)
        write_wav(out/f'voice_{label}_{ts}.wav',audioop.alaw2lin(alaw,2))
    ss7,badss7=hdlc_decode(frames[:,16].tobytes()); ppps,badppp=hdlc_decode(frames[:,17:25].tobytes())
    captures={'ss7':timed_decode(frames[:,16].tobytes(),64000),'isup':[],'map_sms':[],'ppp':timed_decode(frames[:,17:25].tobytes(),512000),'ip_clear':[],'ip_tls':[]}
    for t,p in captures['ss7']:
        call=parse_isup(p)
        if call: calls.append(dict(call,direction=label,time_seconds=t)); captures['isup'].append((t,p))
        try: msg=parse_map(p)
        except (ValueError,IndexError): msg=None
        if msg: sms.append(dict(msg,time_seconds=t))
        if len(p)>8 and p[3]&15==3: captures['map_sms'].append((t,p))
    for t,p in captures['ppp']:
        if p[:4] not in (b'\xff\x03\x00\x21',b'\xff\x03\x00\x57'): continue
        ip=p[4:]
        # Traffic classification by transport tuple; TShark independently verifies actual TLS handshake.
        offset=(ip[0]&15)*4 if ip[0]>>4==4 else 40
        proto=ip[9] if ip[0]>>4==4 else ip[6]
        tls=proto==6 and (int.from_bytes(ip[offset:offset+2],'big')==443 or int.from_bytes(ip[offset+2:offset+4],'big')==443)
        captures['ip_tls' if tls else 'ip_clear'].append((t,ip))
    stats.update({'invalid_ss7':badss7,'invalid_ppp':badppp})
    return captures,calls,sms,stats

def run(inbox,out):
    out.mkdir(parents=True,exist_ok=True); status=[]; allcaps={}; allcalls=[]; allsms=[]
    for label in ('ab','ba'):
        chunks={}
        for file in sorted(inbox.glob(f'{label}_*.sigmf-data')):
            try:
                seq,data,stats=recover(np.fromfile(file,dtype='<c8')); chunks[seq]=data
                status.append(dict(file=file.name,ok=True,sequence=seq,**stats))
            except (ValueError,Exception) as exc:
                # Failures retained; never substitute source data.
                status.append(dict(file=file.name,ok=False,error=str(exc)))
        expected=list(range(len(list(inbox.glob(f'{label}_*.sigmf-data')))))
        if sorted(chunks)!=expected:
            (out/f'incomplete_{label}.json').write_text(json.dumps(sorted(chunks))); continue
        e1=b''.join(chunks[k] for k in sorted(chunks)); (out/f'reconstructed_e1_{label}.bin').write_bytes(e1)
        caps,calls,sms,stats=services(e1,out,label)
        allcalls+=calls; allsms+=sms
        for key,packets in caps.items(): allcaps.setdefault(key,[]).extend(packets)
    for key,packets in allcaps.items():
        write_pcapng(out/f'reconstructed_{key}.pcapng',sorted(packets,key=lambda item:item[0]),140 if key in ('ss7','isup','map_sms') else 9 if key=='ppp' else 101)
    (out/'reconstructed_calls.json').write_text(json.dumps(allcalls,indent=2))
    assembled=[]
    groups={}
    for msg in allsms:
        c=msg.get('concat')
        if c: groups.setdefault(c['reference'],[]).append(msg)
        else: assembled.append(msg)
    for ref,parts in groups.items():
        parts.sort(key=lambda m:m['concat']['part']); total=parts[0]['concat']['total']
        if [p['concat']['part'] for p in parts]==list(range(1,total+1)):
            assembled.append({'text':''.join(p['text'] for p in parts),'encoding':'UCS-2','reference':ref,'segments':total})
    (out/'reconstructed_sms_assembled.json').write_text(json.dumps(assembled,indent=2,ensure_ascii=False))
    # Recover HTTP response body from reconstructed TCP payload sequence numbers.
    from scapy.all import IP,TCP
    streams={}
    for _,raw in allcaps.get('ip_clear',[]):
        if raw[0]>>4!=4: continue
        packet=IP(raw)
        if TCP in packet and packet[TCP].sport==80 and bytes(packet[TCP].payload):
            streams[packet[TCP].seq]=bytes(packet[TCP].payload)
    response=b''.join(streams[k] for k in sorted(streams))
    if b'\r\n\r\n' in response:
        headers,body=response.split(b'\r\n\r\n',1)
        import re
        length=re.search(rb'Content-Length: (\d+)',headers)
        if length and len(body)==int(length[1]): (out/'reconstructed_file.json').write_bytes(body)
    (out/'timeline.json').write_text(json.dumps(sorted(allcalls+allsms,key=lambda m:m['time_seconds']),indent=2,ensure_ascii=False))
    (out/'reconstructed_sms.json').write_text(json.dumps(allsms,indent=2,ensure_ascii=False))
    with (out/'reconstructed_circuit_mapping.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=['direction','cic','timeslot','message','time_seconds']); w.writeheader(); w.writerows(allcalls)
    (out/'receiver_status.json').write_text(json.dumps(status,indent=2))
    return status

if __name__=='__main__':
    import sys
    run(Path(sys.argv[1]),Path(sys.argv[2]))
