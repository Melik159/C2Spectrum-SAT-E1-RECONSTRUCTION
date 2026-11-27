import numpy as np
import pytest
from dvbs.profile import DVBSEncoder

@pytest.mark.parametrize('rate',['1/2','2/3','3/4','5/6','7/8'])
def test_stream_grouping_invariant(rate):
    rng=np.random.default_rng(3421)
    packets=b''.join(bytes([0x47])+rng.bytes(187) for _ in range(16))
    chunked=DVBSEncoder(rate);parts=[chunked.encode_group(packets[:1504]),chunked.encode_group(packets[1504:])]
    whole=DVBSEncoder(rate);reference=whole.encode_group(packets)
    for key in ['randomized','outer_rs','interleaved']:
        assert b''.join(p[key] for p in parts)==reference[key]
    for key in ['mother_bits','punctured_bits','symbols','samples']:
        actual=np.concatenate([p[key] for p in parts])
        if key=='samples': assert np.allclose(actual,reference[key],rtol=0,atol=1e-7)  # complex64 rounding only
        else: assert np.array_equal(actual,reference[key])
    assert np.array_equal(chunked.pending_bit,whole.pending_bit)
    assert np.array_equal(chunked.filter_state,whole.filter_state)

def test_mpeg_transport_ffmpeg_payload_interop():
    import subprocess
    from mpegts.core import mux_e1
    data=np.random.default_rng(138183).bytes(130000)
    p=subprocess.run(['ffmpeg','-v','warning','-f','mpegts','-i','pipe:0','-map','0:0','-c','copy','-f','data','pipe:1'],input=mux_e1(data),capture_output=True)
    assert p.returncode==0 and p.stdout==data
    assert b'PES packet size mismatch' not in p.stderr

def test_filter_drain_matches_direct_convolution():
    rng=np.random.default_rng(4413)
    packets=b''.join(bytes([0x47])+rng.bytes(187) for _ in range(8))
    encoder=DVBSEncoder('3/4');stage=encoder.encode_group(packets)
    impulses=np.zeros(len(stage['symbols'])*4,complex);impulses[::4]=stage['symbols']
    expected=np.convolve(impulses,encoder.filter_taps)
    actual=np.r_[stage['samples'],encoder.flush_filter()]
    assert np.allclose(actual,expected,rtol=0,atol=1e-7)
    assert np.count_nonzero(encoder.filter_state)==0


def test_filter_drain_rejects_unpaired_bit():
    packets=b''.join(bytes([0x47])+bytes(187) for _ in range(8))
    encoder=DVBSEncoder('5/6');encoder.encode_group(packets);encoder.encode_group(packets)
    assert len(encoder.pending_bit)==1
    with pytest.raises(ValueError,match='unpaired'):
        encoder.flush_filter()
