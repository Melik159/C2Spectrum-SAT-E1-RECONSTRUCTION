import numpy as np
import pytest

from dvbs.profile import ConvolutionalEncoder, ConvolutionalInterleaver, DVBSEncoder, energy_disperse, energy_restore
from e1.g704 import FAS, MFAS_BITS, apply_crc4, crc4_smf, find_frame_alignment, monitor
from fec.core import PATTERNS, rs_decode, rs_encode
from mpegts.core import E1_PID, demux_e1, mpeg_crc32, mux_e1, parse_packets


def test_crc32_mpeg2_check_vector():
    # Published CRC catalogue check value, independent of a mux/demux round trip.
    assert mpeg_crc32(b"123456789") == 0x0376E6E7


def test_mpeg_ts_private_e1_and_continuity_negative():
    source = np.random.default_rng(2048).integers(0, 256, 130000, dtype=np.uint8).tobytes()
    stream = mux_e1(source)
    assert len(stream) % (8 * 188) == 0
    packets = parse_packets(stream)
    assert demux_e1(stream) == source
    assert packets[0]["pid"] == 0 and packets[1]["pid"] == 0x100
    assert any(item["pid"] == E1_PID for item in packets)
    damaged = bytearray(stream)
    data_packet = next(item["index"] for item in packets if item["pid"] == E1_PID and item["continuity"] == 1)
    damaged[data_packet * 188 + 3] ^= 1
    with pytest.raises(ValueError, match="continuity"):
        parse_packets(damaged)


def test_dvbs_randomizer_official_initial_bits():
    packets = b"".join(bytes([0x47]) + bytes(187) for _ in range(8))
    randomized = energy_disperse(packets)
    assert randomized[0] == 0xB8
    # EN 300 421 figure 2 shows the first PRBS octet as 00000011.
    assert randomized[1] == 0x03
    assert all(randomized[index * 188] == 0x47 for index in range(1, 8))
    assert energy_restore(randomized) == packets


def test_dvbs_rs_frozen_vector_and_independent_syndromes():
    data = bytes([0x47]) + bytes(range(187))
    codeword = rs_encode(data)
    # Frozen vector generated once from an independent polynomial-division encoder.
    assert codeword[-16:].hex() == "cb5affe1387b816f05dbbda252a44aa3"

    def multiply(a, b):
        value = 0
        while b:
            if b & 1:
                value ^= a
            b >>= 1
            a <<= 1
            if a & 0x100:
                a ^= 0x11D
        return value

    root = 1
    for _ in range(16):
        syndrome = 0
        for byte in codeword:
            syndrome = multiply(syndrome, root) ^ byte
        assert syndrome == 0
        root = multiply(root, 2)
    assert rs_decode(codeword)[0] == data


def test_dvbs_interleaver_sync_route_and_delay():
    data = bytearray(204 * 12)
    data[0] = 0xB8
    data[204] = 0x47
    interleaved = ConvolutionalInterleaver().process(data)
    assert interleaved[0] == 0xB8 and interleaved[204] == 0x47
    assert len(interleaved) == len(data)


@pytest.mark.parametrize("rate", ["1/2", "2/3", "3/4", "5/6", "7/8"])
def test_dvbs_puncturing_table(rate):
    expected = {
        "1/2": [1, 1],
        "2/3": [1, 1, 0, 1],
        "3/4": [1, 1, 0, 1, 1, 0],
        "5/6": [1, 1, 0, 1, 1, 0, 0, 1, 1, 0],
        "7/8": [1, 1, 0, 1, 0, 1, 0, 1, 1, 0, 0, 1, 1, 0],
    }
    assert PATTERNS[rate] == expected[rate]


def test_dvbs_convolutional_independent_impulse():
    impulse = np.array([1, 0, 0, 0, 0, 0, 0], dtype=np.uint8)
    assert ConvolutionalEncoder().process(impulse).tolist() == [1, 1, 0, 1, 0, 0, 1, 1, 1, 1, 1, 0, 1, 1]


def test_separate_dvbs_profile_has_no_experimental_preamble():
    packets = b"".join(bytes([0x47]) + bytes([index]) * 187 for index in range(8))
    stages = DVBSEncoder(rate="3/4").encode_group(packets)
    assert len(stages["randomized"]) == 1504
    assert len(stages["outer_rs"]) == 8 * 204
    assert len(stages["interleaved"]) == 8 * 204
    assert len(stages["symbols"]) * 2 == len(stages["punctured_bits"])


def _independent_crc4(frames):
    block = np.asarray(frames, dtype=np.uint8).copy()
    block[0::2, 0] &= 0x7F
    value = int.from_bytes(block.tobytes(), "big") << 4
    divisor = 0b10011
    while value.bit_length() >= 5:
        value ^= divisor << (value.bit_length() - 5)
    return value


def test_g704_crc4_independent_division_and_multiframe():
    raw = np.random.default_rng(704).integers(0, 256, (48, 32), dtype=np.uint8)
    framed, _ = apply_crc4(raw)
    assert crc4_smf(framed[:8]) == _independent_crc4(framed[:8])
    assert tuple((framed[index, 0] >> 7) & 1 for index in (1, 3, 5, 7, 9, 11)) == MFAS_BITS
    stats = monitor(framed)
    assert stats["crc_multiframe_aligned"] and stats["crc_errors"] == 0


def test_g704_crc4_detects_payload_error():
    raw = np.zeros((48, 32), dtype=np.uint8)
    framed, _ = apply_crc4(raw)
    framed[9, 10] ^= 1
    assert monitor(framed)["crc_errors"] >= 1


def test_g706_alignment_loss_recovery_and_alarms():
    raw = np.zeros((48, 32), dtype=np.uint8)
    framed, _ = apply_crc4(raw)
    found, offset = find_frame_alignment(b"noise" + framed.tobytes())
    assert offset == 5 and len(found) == 48
    broken = framed.copy()
    broken[0, 0] = broken[2, 0] = broken[4, 0] = 0
    assert monitor(broken)["loss_of_alignment_events"] == 1
    alarm = framed.copy()
    alarm[1::2, 0] |= 0x20
    assert monitor(alarm)["rai_frames"] == 24
    assert monitor(np.full((16, 32), 0xFF, dtype=np.uint8))["ais"]
