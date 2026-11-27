"""New synthetic execution using unchanged TX/FEC/channel/RX modules.

Truth stays in this generator/evaluator parent. Only IQ enters the sandbox.
No failed receiver output is replaced with a source byte.
"""
from __future__ import annotations
import sys,os,json,time,math,struct,subprocess,hashlib,resource,gzip,shutil,traceback
from pathlib import Path
import numpy as np
from .common import ROOT,now,write_json,read_json,sha256
from .jobs import path,validate
from .isolation import command,check
from scenario.streaming import build_scenario,iter_e1,ByteTimeline
from scenario.voice_extension import build_voice_scenario
from services.network import generate as network
from framing.burst import encode,PAYLOAD
from modulation.qpsk import modulate,FS
from channel.model import impair
from receiver.streaming_iq import BURST_SAMPLES,E1State
from protocols.wire import ppp,hdlc_frame,write_pcapng
from protocols.validate import parse_stack
from .recover import export as export_services

class Cancelled(Exception):pass

def read_exact(pipe,count):
    out=bytearray()
    while len(out)<count:
        b=pipe.read(count-len(out))
        if not b:raise RuntimeError('receiver_pipe_closed')
        out.extend(b)
    return bytes(out)

class Worker:
    def __init__(self,identifier):
        self.p=path(identifier);self.c=validate(read_json(self.p/'config.json'));self.s=read_json(self.p/'status.json');self.started=time.monotonic();self.completed=0
    def update(self,**values):
        self.s.update(values,updated=now(),wall_seconds=time.monotonic()-self.started);write_json(self.p/'status.json',self.s)
    def checkpoint(self):
        while True:
            action=read_json(self.p/'control.json')['action']
            if action=='stop':raise Cancelled()
            if action!='pause':
                if self.s['state']=='paused':self.update(state='running')
                return
            if self.s['state']!='paused':self.update(state='paused')
            time.sleep(.1)
    def prepare(self):
        tx=self.p/'TRANSMITTER';tx.mkdir()
        if self.c['scenario']=='voice':
            conversations=read_json(ROOT/'artifacts/r3_voice_extension/dialogues_timing.json')
            alaw={d:{v['cic']:(ROOT/f"artifacts/r3_voice_extension/reference_alaw/{v['id']}_{d}.alaw").read_bytes() for v in conversations} for d in ('ab','ba')}
            scenario=build_voice_scenario(conversations,alaw)
            for d in ('ab','ba'):(tx/f'{d}.e1').write_bytes(scenario['frames'][d].tobytes())
        else:
            base=next(n for n in (1,10,60,300) if n>=self.c['seconds']);scenario=build_scenario(base)
            clear,tls,_=network(tx);events={'ab':[],'ba':[]};cursor=.2 if self.c['seconds']<=1 else 1.
            for d,b in clear+tls:
                packet=ppp(b);events[('ab','ba')[d]].append((cursor,packet,{'kind':'IP_REAL'}));cursor+=(len(hdlc_frame(packet))+24)/512000+.001
            for d in ('ab','ba'):
                old=scenario['timelines'][d]['ip'].scheduled
                scenario['timelines'][d]['ip']=ByteTimeline([(p.actual_time,p.payload,p.metadata) for p in old]+events[d],64000)
                remaining=int(self.c['seconds']*8000)*32
                with (tx/f'{d}.e1').open('wb') as f:
                    for frames in iter_e1(scenario,d):
                        raw=frames.tobytes()[:remaining];f.write(raw);remaining-=len(raw)
                        if not remaining:break
        self.total=sum(math.ceil((tx/f'{d}.e1').stat().st_size/PAYLOAD) for d in ('ab','ba'))
        self.update(state='running',total_bursts=self.total)
    def segment(self,d,index,offset,count):
        p=self.p/'segments'/f'{index:03d}'/d;rx=p/'RECEIVER';inbox=p/'inbox';rx.mkdir(parents=True);inbox.mkdir()
        stderr=(p/'receiver.log').open('wb');child=subprocess.Popen(command(inbox,rx),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=stderr)
        errors=erased=bits_total=0;sourcehash=hashlib.sha256();iqhash=hashlib.sha256();records=[];start=time.monotonic()
        try:
            with (self.p/'TRANSMITTER'/f'{d}.e1').open('rb') as f,(p/'bursts.jsonl').open('w') as log:
                f.seek(offset*PAYLOAD)
                for seq in range(count):
                    self.checkpoint();payload=f.read(PAYLOAD)
                    if not payload:break
                    coded,_=encode(payload,seq);clean,_=modulate(coded);clean=np.pad(clean,(0,BURST_SAMPLES-len(clean)))
                    global_seq=offset+seq;phase=.4+2*np.pi*self.c['cfo_hz']*(global_seq*BURST_SAMPLES)/FS
                    params={k:self.c[k] for k in ('cfo_hz','delay','iq_gain','dc')};params['phase']=phase
                    if self.c['awgn']:params['esn0_db']=self.c['esn0_db']
                    impaired=impair(clean,self.c['seed']+(0 if d=='ab' else 800000)+global_seq,**params);raw=impaired.astype('<c8').tobytes();iqhash.update(raw);sourcehash.update(payload)
                    if seq==0:
                        (p/'first.sigmf-data').write_bytes(raw)
                        if index==0:np.savez_compressed(self.p/f'first_{d}.npz',clean_iq=clean,noisy_iq=impaired)
                    child.stdin.write(raw);child.stdin.flush();n,m=struct.unpack('<II',read_exact(child.stdout,8));received=read_exact(child.stdout,n);stat=json.loads(read_exact(child.stdout,m))
                    bits_total+=len(payload)*8
                    if received:
                        if len(received)!=len(payload):raise RuntimeError('receiver_length_mismatch')
                        errors+=int(np.unpackbits(np.bitwise_xor(np.frombuffer(payload,np.uint8),np.frombuffer(received,np.uint8))).sum())
                    else:erased+=len(payload)*8
                    row=dict(stat,global_sequence=global_seq,reference_bytes=len(payload),received_bytes=n);records.append(row);log.write(json.dumps(row)+'\n');log.flush()
                    self.completed+=1;self.update(progress=self.completed/self.total,completed_bursts=self.completed,direction=d,segment=index,bit_errors=errors,erased_bits=erased)
            child.stdin.close();rc=child.wait(timeout=30)
            if rc:raise RuntimeError('receiver_failed')
        finally:
            if child.poll() is None:child.terminate();child.wait(timeout=10)
            stderr.close()
        receiver=read_json(rx/'receiver.json')
        result=dict(direction=d,segment=index,offset=offset,bursts=len(records),reference_bits=bits_total,bit_errors=errors,erased_bits=erased,iq_sha256=iqhash.hexdigest(),source_sha256=sourcehash.hexdigest(),receiver_sha256=sha256(rx/'reconstructed_e1.bin'),receiver=receiver,wall_seconds=time.monotonic()-start)
        write_json(p/'result.json',result);return result
    def aggregate(self,segments):
        out=self.p/'RECEIVER';out.mkdir();runs=[]
        for d in ('ab','ba'):
            selected=[r for r in segments if r['direction']==d];dest=out/f'{d}.e1';monitor=E1State()
            with dest.open('wb') as f:
                for row in selected:
                    src=self.p/'segments'/f"{row['segment']:03d}"/d/'RECEIVER/reconstructed_e1.bin'
                    with src.open('rb') as g:
                        while raw:=g.read(32*8000):f.write(raw);monitor.feed(raw)
            # Monitor after concatenation is meaningful as a continuous stream only
            # if no erased burst has shifted the surviving byte positions.
            erased=sum(r['erased_bits'] for r in selected);bit_errors=sum(r['bit_errors'] for r in selected)
            exact=sha256(dest)==sha256(self.p/'TRANSMITTER'/f'{d}.e1')
            for name,packets,link in [('ss7',monitor.packets['ss7'],140),('ppp',monitor.packets['ppp'],9)]:
                write_pcapng(out/f'{d}_{name}.pcapng',[(i*.000001,p) for i,p in enumerate(packets)],link)
            # These packet captures use packet-index microseconds, not recovered E1
            # chronology when erased gaps exist; their convention is explicit.
            runs.append(dict(direction=d,reference_bits=sum(r['reference_bits'] for r in selected),bit_errors=bit_errors,erased_bits=erased,e1_exact=exact,crc_errors=monitor.crc_errors,crc_checks=monitor.crc_checks,fas_errors=monitor.fas_errors,frames=monitor.frames,continuous_crc_interpretation=not erased,ss7_units=len(monitor.packets['ss7']),ppp_units=len(monitor.packets['ppp']),invalid_hdlc=monitor.ss7.invalid+monitor.ip.invalid,receiver_sha256=sha256(dest),rss_kib=max(r['receiver']['maxrss_kib'] for r in selected)))
            runs[-1]['services']=export_services(dest,out,d,bool(erased))
        result={'config':self.c,'runs':runs,'segments':len(segments)//2,'acquisition_restarts_between_segments':self.c['scenario']=='voice','profile':'B','verdict':'PASS' if all(r['e1_exact'] and not r['crc_errors'] for r in runs) else 'PARTIAL','qualification':'EXPERIMENTAL','packet_timestamps':'relative to surviving E1 bytes; invalid as original chronology when erased gaps exist','historical_results_modified':False,'wall_seconds':time.monotonic()-self.started}
        write_json(self.p/'result.json',result)
        files=[p for p in self.p.rglob('*') if p.is_file() and 'TRANSMITTER' not in p.parts and p.name not in ('status.json','control.json','pid.json','worker.log','MANIFEST_SHA256.txt')]
        (self.p/'MANIFEST_SHA256.txt').write_text(''.join(f'{sha256(p)}  {p.relative_to(self.p)}\n' for p in sorted(files)))
        self.update(state='completed',progress=1.,verdict=result['verdict'],result='result.json')
    def run(self):
        self.update(state='running');self.checkpoint();self.prepare()
        check(self.p/'probe/inbox',self.p/'probe/output')
        count=math.ceil((self.p/'TRANSMITTER/ab.e1').stat().st_size/PAYLOAD);chunk=160 if self.c['scenario']=='voice' else count
        segments=[]
        for i,offset in enumerate(range(0,count,chunk)):
            for d in ('ab','ba'):segments.append(self.segment(d,i,offset,min(chunk,count-offset)))
        self.aggregate(segments)

def main():
    worker=Worker(sys.argv[1])
    try:worker.run()
    except Cancelled:worker.update(state='stopped',verdict='NOT_COMPLETED')
    except Exception as exc:
        traceback.print_exc();worker.update(state='failed',verdict='FAIL',error=str(exc))
if __name__=='__main__':main()
