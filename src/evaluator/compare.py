import hashlib,json,subprocess
import numpy as np
from scapy.utils import RawPcapNgReader

def packets(path): return [bytes(p) for p,_ in RawPcapNgReader(str(path))]

def evaluate(truth,output):
    result={'directions':{},'captures':{},'voice':{},'global_verdict':'PARTIAL'}
    for label in ('ab','ba'):
        ref=(truth/f'e1_{label}.bin').read_bytes(); path=output/f'reconstructed_e1_{label}.bin'
        got=path.read_bytes() if path.exists() else b''
        n=min(len(ref),len(got)); err=int(np.unpackbits(np.bitwise_xor(np.frombuffer(ref[:n],np.uint8),np.frombuffer(got[:n],np.uint8))).sum())
        result['directions'][label]={'exact':got==ref,'reference_bits':len(ref)*8,'recovered_bits':len(got)*8,'bit_errors_on_overlap':err,'ber_on_overlap':err/(8*n) if n else None,'zero_error_upper95_iid':1-.05**(1/(8*n)) if n and err==0 else None}
        for ts in range(1,9):
            path=output/f'voice_{label}_{ts}.alaw'
            result['voice'][f'{label}_{ts}']=path.exists() and path.read_bytes()==(truth/f'voice_{label}_{ts}.alaw').read_bytes()
    for category in ('ss7','isup','map_sms','ip_clear','ip_tls','ppp'):
        a=truth/f'reference_{category}.pcapng'; b=output/f'reconstructed_{category}.pcapng'
        if not b.exists(): result['captures'][category]={'exact_payloads':False}; continue
        ref=packets(a); got=packets(b)
        # MTP2 reference MSUs exclude initialization units, RX includes those from the wire.
        if category=='ss7': got=[p for p in got if (p[2]&63)>=3]
        tshark=subprocess.run(['tshark','-r','-','-T','fields','-e','frame.protocols','-e','_ws.expert.message'],input=b.read_bytes(),capture_output=True)
        tshark.stdout=tshark.stdout.decode(); tshark.stderr=tshark.stderr.decode()
        (output/f'{category}_tshark.txt').write_text(tshark.stdout+tshark.stderr)
        malformed=sum('Malformed' in line for line in tshark.stdout.splitlines())
        result['captures'][category]={'exact_payloads':sorted(ref)==sorted(got),'reference_count':len(ref),'reconstructed_count':len(got),'tshark_returncode':tshark.returncode,'malformed':malformed,'protocols':sorted(set(tshark.stdout.splitlines()))}
    result['recovered_sms_segments']=len(json.loads((output/'reconstructed_sms.json').read_text()))
    result['recovered_isup_messages']=len(json.loads((output/'reconstructed_calls.json').read_text()))
    result['file_exact']=(output/'reconstructed_file.json').exists() and (output/'reconstructed_file.json').read_bytes()==(truth/'file.json').read_bytes()
    result['transport_pass']=all(r['exact'] for r in result['directions'].values())
    return result
