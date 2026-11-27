import json
import numpy as np
from services.voice import generate as voice,write_wav
from services.network import generate as network
from protocols.wire import ppp,hdlc_stream,write_pcapng,scheduled_stream,hdlc_frame
from protocols.ss7 import mtp2,mtp3,isup,map_sms,sms_submit,map_result
from e1.mux import multiplex

def generate(root,seconds=.25):
    root.mkdir(parents=True,exist_ok=True); n=int(seconds*8000)
    clear,tls,version=network(root)
    captures={k:[] for k in ['ss7','isup','map_sms','ip_clear','ip_tls','ppp']}
    calls=[]; sms=[]
    scheduled_ip=[[],[]]; cursor=.005
    for category,items in (('ip_clear',clear),('ip_tls',tls)):
        for direction,p in items:
            frame=ppp(p); scheduled_ip[direction].append((cursor,frame))
            captures[category].append((round(cursor*64000)/64000,p)); captures['ppp'].append((round(cursor*64000)/64000,frame))
            cursor+=(len(hdlc_frame(frame))+24)/512000+.001
    if cursor>seconds: raise ValueError('network scenario needs longer E1 duration')
    for d,label in enumerate(('ab','ba')):
        voices={}
        for ts in range(1,9):
            # CIC 1/2 are connected between ANM and REL. CIC 3 is unanswered,
            # CIC 4 is rejected, and TS5..8 are idle in this coherent scenario.
            intervals=[(.06+(ts-1)*.002,.20+(ts-1)*.002)] if ts in (1,2) else []
            pcm,alaw=voice(n,ts,d,intervals); voices[ts]=alaw
            write_wav(root/f'voice_{label}_{ts}.wav',pcm); (root/f'voice_{label}_{ts}.alaw').write_bytes(alaw)
        signaling=[(0.,mtp2(status=0)),(.001,mtp2(status=1)),(.002,mtp2())]
        msu=[]
        for cic in (1,2,3,4):
            # Two established, one unanswered, one rejected call. Compressed lab timing.
            events=[1,6,9,12,16] if cic<=2 else ([1,6,12,16] if cic==3 else [1,12,16])
            for typ in events:
                direction=0 if typ in (1,12) else 1
                if direction!=d: continue
                t={1:.02,6:.04,9:.06,12:.20,16:.22}[typ]+(cic-1)*.002
                msu.append((t,mtp3(isup(cic,typ),5,opc=1+d,dpc=2-d,sls=cic)))
                calls.append({'direction':label,'cic':cic,'type':typ})
        if d==0:
            for i,(text,ucs,part) in enumerate([('Synthetic SMS',False,None),('Essai Ω',True,None),('Message long A',True,(7,2,1)),('Message long B',True,(7,2,2))]):
                tpdu=sms_submit(text,ucs,part)
                msu.append((.12+i*.018,mtp3(map_sms(tpdu,i+1),3,opc=1,dpc=2)))
                sms.append({'text':text,'ucs2':ucs,'part':part})
        if d==1:
            for i in range(4):
                msu.append((.135+i*.018,mtp3(map_result(i+1),3,opc=2,dpc=1)))
        for fsn,(t,payload) in enumerate(sorted(msu,key=lambda item:item[0])):
            signaling.append((t,mtp2(payload,fsn)))
        signal_bytes,timed=scheduled_stream(signaling,n,64000)
        for t,pkt in timed:
            if pkt[2]>=3:
                captures['ss7'].append((t,pkt)); captures['isup' if pkt[3]&15==5 else 'map_sms'].append((t,pkt))
        ip_bytes,_=scheduled_stream(scheduled_ip[d],n*8,512000)
        e1=multiplex(voices,signal_bytes,ip_bytes,n)
        (root/f'e1_{label}.bin').write_bytes(e1)
    for category,packets in captures.items():
        link=140 if category in ('ss7','isup','map_sms') else (9 if category=='ppp' else 101)
        write_pcapng(root/f'reference_{category}.pcapng',sorted(packets,key=lambda item:item[0]),link)
    (root/'services.json').write_text(json.dumps({'calls':calls,'sms':sms,'tls':version,'seconds':seconds},indent=2))
