import numpy as np

from protocols.wire import hdlc_stream
from scenario.streaming import StreamingHDLCDecoder, build_scenario, iter_e1


def test_streaming_hdlc_across_arbitrary_chunks():
    packets = [b"first", bytes(range(100)), b"last"]
    stream = hdlc_stream(packets, 400)
    decoder = StreamingHDLCDecoder(64000)
    recovered = []
    for start in range(0, len(stream), 13):
        recovered.extend(packet for _, packet in decoder.feed(stream[start : start + 13]))
    assert recovered == packets
    assert decoder.invalid == 0


def test_one_second_streaming_scenario_services():
    scenario = build_scenario(1)
    assert scenario["peak_simultaneous_calls"] == 2
    assert scenario["inactive_seconds"] > 0
    for direction in ("ab", "ba"):
        ss7 = StreamingHDLCDecoder(64000)
        ip = StreamingHDLCDecoder(512000)
        recovered_ss7 = []
        recovered_ip = []
        frames_seen = 0
        for frames in iter_e1(scenario, direction, chunk_frames=800):
            frames_seen += len(frames)
            recovered_ss7.extend(packet for _, packet in ss7.feed(frames[:, 16].tobytes()))
            recovered_ip.extend(packet for _, packet in ip.feed(frames[:, 17:25].tobytes()))
        assert frames_seen == 8000
        assert recovered_ss7 == scenario["expected_ss7"][direction]
        assert recovered_ip == scenario["expected_ip"][direction]
        assert ss7.invalid == ip.invalid == 0
