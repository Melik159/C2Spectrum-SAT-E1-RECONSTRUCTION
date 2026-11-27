"""Bounded MPEG-TS syntax for the synthetic private-data profile.

PAT, PMT, transport headers, continuity counters and PES framing follow the
MPEG-2 systems syntax.  Mapping raw E1 into private_stream_1 is a documented
laboratory convention and is not claimed as a standardized E1 adaptation.
"""
from __future__ import annotations

import struct
from collections import defaultdict

PACKET_SIZE = 188
SYNC = 0x47
PAT_PID = 0x0000
PMT_PID = 0x0100
E1_PID = 0x0101


def mpeg_crc32(data: bytes) -> int:
    """CRC-32/MPEG-2: poly 0x04C11DB7, init all ones, no reflection/xorout."""
    crc = 0xFFFFFFFF
    for byte in data:
        crc ^= byte << 24
        for _ in range(8):
            crc = ((crc << 1) ^ (0x04C11DB7 if crc & 0x80000000 else 0)) & 0xFFFFFFFF
    return crc


def _section(table_id: int, body: bytes) -> bytes:
    section_length = len(body) + 4
    if section_length > 0x3FF:
        raise ValueError("PSI section too large")
    head = bytes([table_id, 0xB0 | (section_length >> 8), section_length & 0xFF])
    value = head + body
    return value + mpeg_crc32(value).to_bytes(4, "big")


def pat_section(program: int = 1, pmt_pid: int = PMT_PID) -> bytes:
    body = struct.pack(">HBBB", 1, 0xC1, 0, 0) + struct.pack(">HH", program, 0xE000 | pmt_pid)
    return _section(0x00, body)


def pmt_section(program: int = 1, pcr_pid: int = E1_PID, data_pid: int = E1_PID) -> bytes:
    body = struct.pack(">HBBBHH", program, 0xC1, 0, 0, 0xE000 | pcr_pid, 0xF000)
    body += bytes([0x06]) + struct.pack(">HH", 0xE000 | data_pid, 0xF000)
    return _section(0x02, body)


def _packet(pid: int, payload: bytes, continuity: int, payload_start: bool = False) -> bytes:
    if len(payload) > 184:
        raise ValueError("TS payload too large")
    header = bytes(
        [
            SYNC,
            (0x40 if payload_start else 0) | ((pid >> 8) & 0x1F),
            pid & 0xFF,
            0x10 | (continuity & 0x0F),
        ]
    )
    if len(payload) == 184:
        return header + payload
    # Remaining bytes belong to adaptation stuffing, not PES payload.
    adaptation_length = 183 - len(payload)
    adaptation = bytes([adaptation_length])
    if adaptation_length:
        adaptation += b"\x00" + bytes([0xFF]) * (adaptation_length - 1)
    header = header[:3] + bytes([0x30 | (continuity & 0x0F)])
    return header + adaptation + payload


def _section_packet(pid: int, section: bytes) -> bytes:
    if len(section) > 183:
        raise ValueError("single-packet PSI section required")
    return _packet(pid, b"\x00" + section, 0, True)


def _packetize_pes(payload: bytes, pid: int = E1_PID, continuity: int = 0) -> tuple[list[bytes], int]:
    if len(payload) > 65532:
        raise ValueError("PES payload too large")
    pes = b"\x00\x00\x01\xbd" + (len(payload) + 3).to_bytes(2, "big") + b"\x80\x00\x00" + payload
    packets = []
    for offset in range(0, len(pes), 184):
        packets.append(_packet(pid, pes[offset : offset + 184], continuity, offset == 0))
        continuity = (continuity + 1) & 0x0F
    return packets, continuity


def mux_e1(e1: bytes, pad_dvbs_superframe: bool = True) -> bytes:
    packets = [_section_packet(PAT_PID, pat_section()), _section_packet(PMT_PID, pmt_section())]
    continuity = 0
    for offset in range(0, len(e1), 60000):
        group, continuity = _packetize_pes(e1[offset : offset + 60000], E1_PID, continuity)
        packets.extend(group)
    if pad_dvbs_superframe:
        null_continuity = 0
        while len(packets) % 8:
            packets.append(_packet(0x1FFF, bytes([0xFF]) * 184, null_continuity))
            null_continuity = (null_continuity + 1) & 0x0F
    return b"".join(packets)


def parse_packets(stream: bytes) -> list[dict]:
    if len(stream) % PACKET_SIZE:
        raise ValueError("MPEG-TS length is not a multiple of 188")
    counters: dict[int, int] = {}
    parsed = []
    for index in range(0, len(stream), PACKET_SIZE):
        packet = stream[index : index + PACKET_SIZE]
        if packet[0] != SYNC:
            raise ValueError(f"MPEG-TS sync loss at packet {index // PACKET_SIZE}")
        pid = ((packet[1] & 0x1F) << 8) | packet[2]
        transport_error = bool(packet[1] & 0x80)
        payload_start = bool(packet[1] & 0x40)
        adaptation = (packet[3] >> 4) & 3
        continuity = packet[3] & 0x0F
        if transport_error or adaptation == 0:
            raise ValueError("unsupported or errored MPEG-TS packet")
        offset = 4
        if adaptation & 2:
            offset += 1 + packet[4]
        payload = packet[offset:] if adaptation & 1 else b""
        if payload:
            expected = counters.get(pid, continuity)
            if continuity != expected:
                raise ValueError(f"continuity error on PID {pid:#x}")
            counters[pid] = (continuity + 1) & 0x0F
        parsed.append(
            {
                "index": index // PACKET_SIZE,
                "pid": pid,
                "payload_start": payload_start,
                "continuity": continuity,
                "payload": payload,
            }
        )
    return parsed


def _validate_psi(payload: bytes, expected_table: int) -> bytes:
    if not payload:
        raise ValueError("empty PSI payload")
    pointer = payload[0]
    section = payload[1 + pointer :]
    if len(section) < 3 or section[0] != expected_table:
        raise ValueError("PSI table id")
    length = ((section[1] & 0x0F) << 8) | section[2]
    section = section[: 3 + length]
    if len(section) != 3 + length or mpeg_crc32(section) != 0:
        raise ValueError("PSI CRC")
    return section


def demux_e1(stream: bytes) -> bytes:
    packets = parse_packets(stream)
    pat = next((item for item in packets if item["pid"] == PAT_PID), None)
    pmt = next((item for item in packets if item["pid"] == PMT_PID), None)
    if not pat or not pmt:
        raise ValueError("PAT/PMT missing")
    _validate_psi(pat["payload"], 0x00)
    _validate_psi(pmt["payload"], 0x02)
    pes_packets = [item for item in packets if item["pid"] == E1_PID]
    groups: list[bytearray] = []
    for item in pes_packets:
        if item["payload_start"]:
            groups.append(bytearray())
        if not groups:
            raise ValueError("PES continuation without start")
        groups[-1].extend(item["payload"])
    output = bytearray()
    for group in groups:
        if group[:4] != b"\x00\x00\x01\xbd" or len(group) < 9:
            raise ValueError("private_stream_1 PES header")
        length = int.from_bytes(group[4:6], "big")
        end = 6 + length
        if end > len(group) or group[6:9] != b"\x80\x00\x00":
            raise ValueError("truncated or unsupported PES")
        output.extend(group[9:end])
    return bytes(output)
