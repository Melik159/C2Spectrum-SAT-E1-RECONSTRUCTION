"""Limited ITU routing-label / basic ISUP / connectionless MAP laboratory subset."""
import struct
NAMES={1:'IAM',6:'ACM',9:'ANM',12:'REL',16:'RLC'}

def mtp3(payload,si,opc=1,dpc=2,sls=0):
    return bytes([0x80|si])+struct.pack('<I',dpc|(opc<<14)|(sls<<28))+payload

def mtp2(payload=b'',fsn=0,bsn=127,status=None):
    if status is not None: payload=bytes([status])
    return bytes([0x80|bsn,0x80|(fsn&127),min(len(payload),63)])+payload

def isup(cic,typ):
    data=struct.pack('<H',cic)+bytes([typ])
    if typ==1:
        # Nature, forward call indicators, calling category, medium; called party BCD 0002.
        data+=bytes.fromhex('00 00 60 0a 03 02 00 04 03 10 00 20')
    elif typ==6: data+=bytes.fromhex('14 14 00')
    elif typ in (9,16): data+=b'\x00'
    elif typ==12: data+=bytes.fromhex('02 00 02 80 90')
    return data

def parse_isup(packet):
    if len(packet)<11 or packet[2]<3 or packet[3]&15!=5: return None
    cic=int.from_bytes(packet[8:10],'little')&0xfff; typ=packet[10]
    return {'cic':cic,'timeslot':cic if 1<=cic<=8 else None,'message':NAMES.get(typ,str(typ))}

def tlv(tag,data):
    n=len(data); length=bytes([n]) if n<128 else bytes([0x81,n])
    return bytes([tag])+length+data

def gsm7(text):
    # Supported laboratory alphabet: ASCII letters, digits, spaces, punctuation shared with GSM 03.38.
    if any(not (32<=ord(c)<=122) or c in '@$[\\]^`' for c in text): raise ValueError('outside tested GSM alphabet')
    value=sum(ord(c)<<(7*i) for i,c in enumerate(text))
    return value.to_bytes((len(text)*7+7)//8,'little')

def sms_submit(text,ucs2=False,part=None):
    if part and not ucs2: raise ValueError('concatenation currently UCS-2 only')
    ud=text.encode('utf-16-be') if ucs2 else gsm7(text)
    if part: ud=bytes([5,0,3,*part])+ud
    udl=len(ud) if ucs2 else len(text)
    return bytes([0x41 if part else 1,0,4,0x81,0,0x20,0,8 if ucs2 else 0,udl])+ud

def parse_sms(tpdu):
    if len(tpdu)<9 or tpdu[0]&3!=1: raise ValueError('SMS-SUBMIT required')
    nd=tpdu[2]; pos=4+(nd+1)//2; dcs=tpdu[pos+1]; n=tpdu[pos+2]; ud=tpdu[pos+3:]
    concat=None
    if tpdu[0]&64:
        if ud[:3]!=b'\x05\x00\x03': raise ValueError('UDH unsupported')
        concat={'reference':ud[3],'total':ud[4],'part':ud[5]}; ud=ud[6:]; n-=6
    if dcs==8: text=ud[:n].decode('utf-16-be')
    elif dcs==0:
        v=int.from_bytes(ud,'little'); text=''.join(chr((v>>(7*i))&127) for i in range(n))
    else: raise ValueError('DCS unsupported')
    return {'text':text,'encoding':'UCS-2' if dcs==8 else 'GSM7','concat':concat,'destination':'0002'}

def map_sms(tpdu,transaction=1):
    # mo-ForwardSM argument: DA serviceCentreAddressDA [4], OA msisdn [2], SM-RP-UI OCTET STRING.
    arg=tlv(0x30,tlv(0x84,bytes.fromhex('810000'))+tlv(0x82,bytes.fromhex('810010'))+tlv(4,tpdu))
    invoke=tlv(0xa1,tlv(2,b'\x01')+tlv(2,b'\x2e')+arg)
    dialogue=bytes.fromhex('6b1a2818060700118605010101a00d600ba109060704000001001503')
    tcap=tlv(0x62,tlv(0x48,transaction.to_bytes(4,'big'))+dialogue+tlv(0x6c,invoke))
    called=bytes.fromhex('43 02 00 08'); calling=bytes.fromhex('43 01 00 08')
    return b'\x09\x00\x03\x07\x0b'+bytes([4])+called+bytes([4])+calling+bytes([len(tcap)])+tcap

def read_tlvs(data):
    pos=0
    while pos<len(data):
        tag=data[pos]; n=data[pos+1]; pos+=2
        if n&128:
            k=n&127; n=int.from_bytes(data[pos:pos+k],'big'); pos+=k
        if pos+n>len(data): raise ValueError('truncated BER')
        yield tag,data[pos:pos+n]; pos+=n

def parse_map(packet):
    if len(packet)<24 or packet[3]&15!=3: return None
    sccp=packet[8:]; ptr=4+sccp[4]; data=sccp[ptr+1:ptr+1+sccp[ptr]]
    def search(blob):
        for tag,value in read_tlvs(blob):
            if tag==4:
                try: return parse_sms(value)
                except (ValueError,UnicodeDecodeError): pass
            if tag&32:
                got=search(value)
                if got: return got
    return search(data)

def map_result(transaction):
    result=tlv(0xa2,tlv(2,b'\x01')+tlv(0x30,tlv(2,b'\x2e')+tlv(0x30,b'')))
    tcap=tlv(0x64,tlv(0x49,transaction.to_bytes(4,'big'))+tlv(0x6c,result))
    return bytes.fromhex('09 00 03 07 0b 04 43 01 00 08 04 43 02 00 08')+bytes([len(tcap)])+tcap
