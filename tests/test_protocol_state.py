import numpy as np

from e1.mux import synchronize
from protocols.ss7 import isup, map_result, map_sms, mtp2, mtp3, sms_submit
from protocols.validate import parse_stack, validate_protocol
from protocols.wire import timed_decode
from transmitter.generate import generate


def test_parse_full_map_tcap_sccp_stack():
    packet = mtp2(mtp3(map_sms(sms_submit("Synthetic SMS"), 7), 3, opc=1, dpc=2), 3)
    stack = parse_stack(packet)
    assert stack["mtp3"] == {"ni": 2, "si": 3, "dpc": 2, "opc": 1, "sls": 0}
    assert stack["sccp"]["called"] == "43020008"
    assert stack["tcap"] == {"message": "BEGIN", "transaction_id": 7, "component": "INVOKE", "invoke_id": 1, "operation_code": 46}
    assert stack["sms"]["text"] == "Synthetic SMS"
    result = parse_stack(mtp2(mtp3(map_result(7), 3, opc=2, dpc=1), 2))
    assert result["tcap"]["message"] == "END" and result["tcap"]["transaction_id"] == 7


def test_protocol_state_and_pcm_timeline(tmp_path):
    generate(tmp_path, 0.25)
    packets = []
    matrices = {}
    for direction in ("ab", "ba"):
        frames, _ = synchronize((tmp_path / f"e1_{direction}.bin").read_bytes())
        matrices[direction] = frames
        packets.extend((time, direction, packet) for time, packet in timed_decode(frames[:, 16].tobytes(), 64000) if (packet[2] & 0x3F) >= 3)
    result = validate_protocol(packets, matrices)
    assert result["verdict"] == "PASS", result["errors"]
    assert len(result["calls"]) == 4
    assert len(result["transactions"]) == 4
    assert result["sms_count"] == 4
    assert result["concatenated_references"] == {"7": [1, 2]}
    assert result["pcm"]["verdict"] == "PASS"


def test_protocol_state_rejects_invalid_transition():
    packets = [
        (0.01, "ab", mtp2(mtp3(isup(1, 1), 5, opc=1, dpc=2), 0)),
        (0.02, "ba", mtp2(mtp3(isup(1, 9), 5, opc=2, dpc=1), 0)),
    ]
    result = validate_protocol(packets)
    assert result["verdict"] == "FAIL"
    assert any(item.get("error") == "invalid ISUP transition" for item in result["errors"])
