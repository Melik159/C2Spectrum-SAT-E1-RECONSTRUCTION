"""Bounded-memory E1 service generation and incremental HDLC decoding."""
from __future__ import annotations

import audioop
import math
import struct
from dataclasses import dataclass

import numpy as np

from e1.g704 import apply_crc4
from protocols.ss7 import isup, map_result, map_sms, mtp2, mtp3, sms_submit
from protocols.wire import hdlc_decode, hdlc_frame, pack_lsb, ppp


def _checksum(data: bytes) -> int:
    if len(data) % 2:
        data += b"\x00"
    value = sum(struct.unpack(f">{len(data) // 2}H", data))
    while value >> 16:
        value = (value & 0xFFFF) + (value >> 16)
    return (~value) & 0xFFFF


def ipv4_udp(payload: bytes, reverse: bool = False, identification: int = 0) -> bytes:
    src = bytes([192, 0, 2, 2 if reverse else 1])
    dst = bytes([192, 0, 2, 1 if reverse else 2])
    sport, dport = ((12001, 12000) if reverse else (12000, 12001))
    udp = struct.pack(">HHHH", sport, dport, len(payload) + 8, 0) + payload
    header = struct.pack(">BBHHHBBH4s4s", 0x45, 0, 20 + len(udp), identification & 0xFFFF, 0x4000, 64, 17, 0, src, dst)
    header = header[:10] + struct.pack(">H", _checksum(header)) + header[12:]
    return header + udp


@dataclass
class Scheduled:
    requested_time: float
    actual_time: float
    payload: bytes
    metadata: dict


class ByteTimeline:
    def __init__(self, events: list[tuple[float, bytes, dict]], byte_rate: int):
        self.byte_rate = byte_rate
        self.segments: list[tuple[int, bytes]] = []
        self.scheduled: list[Scheduled] = []
        end = 0
        for requested, payload, metadata in sorted(events, key=lambda item: item[0]):
            bits = hdlc_frame(payload)
            flag = [0, 1, 1, 1, 1, 1, 1, 0]
            bits += (flag * 2)[: (-len(bits)) % 8]
            encoded = pack_lsb(bits)
            start = max(end, int(round(requested * byte_rate)))
            self.segments.append((start, encoded))
            self.scheduled.append(Scheduled(requested, start / byte_rate, payload, metadata))
            end = start + len(encoded) + 1

    def read(self, offset: int, length: int) -> bytes:
        output = bytearray([0x7E]) * length
        end = offset + length
        for start, data in self.segments:
            segment_end = start + len(data)
            if segment_end <= offset:
                continue
            if start >= end:
                break
            left = max(start, offset)
            right = min(segment_end, end)
            output[left - offset : right - offset] = data[left - start : right - start]
        return bytes(output)


class StreamingHDLCDecoder:
    """Incremental RFC 1662-style flag/framing decoder with bounded frame state."""

    FLAG = [0, 1, 1, 1, 1, 1, 1, 0]

    def __init__(self, bit_rate: int):
        self.bit_rate = bit_rate
        self.since_flag: list[int] = []
        self.total_bits = 0
        self.last_flag_end = 0
        self.invalid = 0

    def feed(self, data: bytes) -> list[tuple[float, bytes]]:
        packets = []
        for byte in data:
            # Idle fill is an octet-aligned flag.  Once a previous flag has
            # closed the frame, skip it in O(1) instead of visiting eight bits.
            if byte == 0x7E and not self.since_flag:
                self.total_bits += 8
                self.last_flag_end = self.total_bits
                continue
            for index in range(8):
                self.since_flag.append((byte >> index) & 1)
                self.total_bits += 1
                if len(self.since_flag) >= 8 and self.since_flag[-8:] == self.FLAG:
                    frame = self.since_flag[:-8]
                    if len(frame) >= 24:
                        wrapped = pack_lsb(self.FLAG + frame + self.FLAG)
                        decoded, invalid = hdlc_decode(wrapped)
                        self.invalid += invalid
                        if decoded:
                            packets.append((self.last_flag_end / self.bit_rate, decoded[0]))
                    self.since_flag = []
                    self.last_flag_end = self.total_bits
        return packets


def _call_templates(base: float, cycle: int) -> list[dict]:
    return [
        {"id": cycle * 10 + 1, "cic": 1, "events": [(base + .05, 1), (base + .08, 6), (base + .12, 9), (base + .75, 12), (base + .80, 16)]},
        {"id": cycle * 10 + 2, "cic": 2, "events": [(base + .09, 1), (base + .13, 6), (base + .18, 9), (base + .65, 12), (base + .70, 16)]},
        {"id": cycle * 10 + 3, "cic": 3, "events": [(base + .25, 1), (base + .30, 6), (base + .50, 12), (base + .55, 16)]},
    ]


def build_scenario(duration: int) -> dict:
    if duration not in (1, 10, 60, 300):
        raise ValueError("qualified durations are 1, 10, 60 and 300 seconds")
    ss7_events = {"ab": [], "ba": []}
    ip_events = {"ab": [], "ba": []}
    calls = []
    transaction = 1
    bases = [float(value) for value in range(0, duration, 5) if value + .85 <= duration]
    for cycle, base in enumerate(bases):
        for call in _call_templates(base, cycle):
            calls.append(call)
            for timestamp, kind in call["events"]:
                direction = "ab" if kind in (1, 12) else "ba"
                opc, dpc = ((1, 2) if direction == "ab" else (2, 1))
                ss7_events[direction].append((timestamp, mtp3(isup(call["cic"], kind), 5, opc=opc, dpc=dpc, sls=call["cic"]), {"kind": "ISUP", "cic": call["cic"], "message": kind}))
        texts = [("R2 synthetic SMS", False, None)]
        if duration >= 10 and cycle % 2 == 1:
            texts += [("R2 segment A", True, (cycle + 20, 2, 1)), ("R2 segment B", True, (cycle + 20, 2, 2))]
        for part_index, (text, ucs2, concat) in enumerate(texts):
            begin = base + .32 + .04 * part_index
            tid = transaction
            transaction += 1
            ss7_events["ab"].append((begin, mtp3(map_sms(sms_submit(text, ucs2, concat), tid), 3, opc=1, dpc=2), {"kind": "SMS_BEGIN", "transaction": tid}))
            ss7_events["ba"].append((begin + .035, mtp3(map_result(tid), 3, opc=2, dpc=1), {"kind": "SMS_END", "transaction": tid}))
        for session in range(2):
            sid = cycle * 2 + session
            start = base + .20 + session * .07
            for step, delta in (("START", 0), ("DATA", .12), ("END", .28)):
                request = f"SESSION:{sid}:{step}".encode()
                response = f"SESSION:{sid}:{step}:ACK".encode()
                ip_events["ab"].append((start + delta, ppp(ipv4_udp(request, False, sid)), {"kind": "IP", "session": sid, "step": step}))
                ip_events["ba"].append((start + delta + .015, ppp(ipv4_udp(response, True, sid)), {"kind": "IP", "session": sid, "step": step}))

    timelines = {}
    actual_call_events = []
    for direction in ("ab", "ba"):
        ordered = sorted(ss7_events[direction], key=lambda item: item[0])
        framed = []
        for fsn, (timestamp, payload, metadata) in enumerate(ordered):
            framed.append((timestamp, mtp2(payload, fsn), metadata))
        ss7 = ByteTimeline(framed, 8000)
        ip = ByteTimeline(ip_events[direction], 64000)
        timelines[direction] = {"ss7": ss7, "ip": ip}
        actual_call_events.extend(
            {**item.metadata, "time": item.actual_time, "direction": direction}
            for item in ss7.scheduled
            if item.metadata["kind"] == "ISUP"
        )
    intervals = {}
    for cic in (1, 2, 3):
        events = sorted((item for item in actual_call_events if item["cic"] == cic), key=lambda item: item["time"])
        starts = [item["time"] for item in events if item["message"] == 9]
        ends = [item["time"] for item in events if item["message"] == 12]
        intervals[cic] = list(zip(starts, ends))
    connected = []
    for values in intervals.values():
        connected.extend(values)
    points = sorted({0.0, float(duration), *(value for pair in connected for value in pair)})
    active_time = 0.0
    peak = 0
    for left, right in zip(points, points[1:]):
        middle = (left + right) / 2
        active = sum(start <= middle < end for start, end in connected)
        if active:
            active_time += right - left
        peak = max(peak, active)
    return {
        "duration": duration,
        "timelines": timelines,
        "intervals": intervals,
        "expected_ss7": {direction: [item.payload for item in timelines[direction]["ss7"].scheduled] for direction in ("ab", "ba")},
        "expected_ip": {direction: [item.payload for item in timelines[direction]["ip"].scheduled] for direction in ("ab", "ba")},
        "active_call_seconds": active_time,
        "inactive_seconds": duration - active_time,
        "peak_simultaneous_calls": peak,
        "call_attempts": len(calls),
        "sms_transactions": transaction - 1,
        "ip_sessions": len(bases) * 2,
    }


def iter_e1(scenario: dict, direction: str, chunk_frames: int = 8000):
    """Yield CRC-4 E1 matrices without materializing the full duration."""
    duration = scenario["duration"]
    total_frames = duration * 8000
    if chunk_frames % 16:
        raise ValueError("chunk_frames must preserve 16-frame CRC multiframes")
    previous_crc = 0
    timeline = scenario["timelines"][direction]
    tone = {cic: np.sin(2 * np.pi * (300 + 50 * cic) * np.arange(8000) / 8000) for cic in range(1, 4)}
    for frame_start in range(0, total_frames, chunk_frames):
        count = min(chunk_frames, total_frames - frame_start)
        frames = np.full((count, 32), 0x55, dtype=np.uint8)
        frames[:, 1:9] = 0xD5
        indices = np.arange(frame_start, frame_start + count)
        times = indices / 8000
        for cic in range(1, 4):
            active = np.zeros(count, dtype=bool)
            for start, end in scenario["intervals"][cic]:
                active |= (times >= start) & (times < end)
            samples = np.zeros(count, dtype="<i2")
            samples[active] = (tone[cic][indices[active] % 8000] * 7000).astype("<i2")
            frames[:, cic] = np.frombuffer(audioop.lin2alaw(samples.tobytes(), 2), np.uint8)
        frames[:, 16] = np.frombuffer(timeline["ss7"].read(frame_start, count), np.uint8)
        ip = timeline["ip"].read(frame_start * 8, count * 8)
        frames[:, 17:25] = np.frombuffer(ip, np.uint8).reshape(count, 8)
        frames, previous_crc = apply_crc4(frames, previous_crc)
        yield frames
