"""Real local TLS 1.3 via OpenSSL MemoryBIO; synthetic TCP/IP packetization."""
import datetime, ssl
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import hashes,serialization
from scapy.all import IP,IPv6,UDP,TCP,ICMP,DNS,DNSQR,DNSRR,Raw

def tls_exchange(directory):
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'lab.invalid')])
    cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
          .serial_number(1).not_valid_before(datetime.datetime(2020,1,1)).not_valid_after(datetime.datetime(2040,1,1))
          .add_extension(x509.SubjectAlternativeName([x509.DNSName('lab.invalid')]),False).sign(key,hashes.SHA256()))
    kp=directory/'lab-key.pem'; cp=directory/'lab-cert.pem'
    kp.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption())); kp.chmod(0o600)
    cp.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    server=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); server.load_cert_chain(cp,kp)
    client=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); client.load_verify_locations(cp)
    for ctx in (client,server):
        ctx.minimum_version=ctx.maximum_version=ssl.TLSVersion.TLSv1_3
        ctx.keylog_filename=str(directory/'tls-secrets.log')
    ins=[ssl.MemoryBIO(),ssl.MemoryBIO()]; outs=[ssl.MemoryBIO(),ssl.MemoryBIO()]
    ends=[client.wrap_bio(ins[0],outs[0],server_hostname='lab.invalid'),server.wrap_bio(ins[1],outs[1],server_side=True)]
    flights=[]
    def pump():
        for i in (0,1):
            data=outs[i].read()
            if data: flights.append((i,data)); ins[1-i].write(data)
    done=[False,False]
    for _ in range(20):
        for i in (0,1):
            if not done[i]:
                try: ends[i].do_handshake(); done[i]=True
                except ssl.SSLWantReadError: pass
            pump()
        if all(done): break
    if not all(done): raise RuntimeError('TLS handshake did not complete')
    request=b'GET /secret HTTP/1.1\r\nHost: lab.invalid\r\n\r\n'
    response=b'HTTP/1.1 200 OK\r\nContent-Length: 20\r\n\r\nsynthetic TLS secret'
    ends[0].write(request); pump(); assert ends[1].read()==request
    ends[1].write(response); pump(); assert ends[0].read()==response
    for i in (0,1):
        try: ends[i].unwrap()
        except ssl.SSLWantReadError: pass
        pump()
    (directory/'tls-plaintext.bin').write_bytes(request+response)
    return flights,ends[0].version() or 'TLSv1.3'

def tcp_session(flights,port):
    seq=[1000,9000]; ips=['192.0.2.1','192.0.2.2']; ports=[40000+port,port]; packets=[]
    def emit(i,flags,payload=b'',ack=None):
        p=IP(src=ips[i],dst=ips[1-i])/TCP(sport=ports[i],dport=ports[1-i],seq=seq[i],ack=seq[1-i] if ack is None else ack,flags=flags)
        if payload: p/=Raw(payload)
        packets.append((i,bytes(p))); seq[i]+=len(payload)+(1 if 'S' in flags or 'F' in flags else 0)
    emit(0,'S',ack=0); emit(1,'SA'); emit(0,'A')
    for i,data in flights:
        for start in range(0,len(data),1200):
            emit(i,'PA',data[start:start+1200]); emit(1-i,'A')
    emit(0,'FA'); emit(1,'A'); emit(1,'FA'); emit(0,'A')
    return packets

def generate(directory):
    flights,version=tls_exchange(directory)
    tls=tcp_session(flights,443)
    body=b'{"experiment":"SAT-E1","synthetic":true}\n'
    http=tcp_session([(0,b'GET /file.json HTTP/1.1\r\nHost: lab.invalid\r\n\r\n'),(1,b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: '+str(len(body)).encode()+b'\r\n\r\n'+body)],80)
    clear=[(0,bytes(IP(src='192.0.2.1',dst='192.0.2.2')/ICMP(id=7,seq=1)/b'lab')),
           (1,bytes(IP(src='192.0.2.2',dst='192.0.2.1')/ICMP(type=0,id=7,seq=1)/b'lab')),
           (0,bytes(IP(src='192.0.2.1',dst='192.0.2.2')/UDP(sport=53000,dport=53)/DNS(id=1,qd=DNSQR(qname='lab.invalid')))),
           (1,bytes(IP(src='192.0.2.2',dst='192.0.2.1')/UDP(sport=53,dport=53000)/DNS(id=1,qr=1,qd=DNSQR(qname='lab.invalid'),an=DNSRR(rrname='lab.invalid',rdata='192.0.2.2')))),
           (0,bytes(IPv6(src='2001:db8::1',dst='2001:db8::2')/UDP(sport=12000,dport=12001)/Raw(body)))]+http
    (directory/'file.json').write_bytes(body)
    return clear,tls,version
