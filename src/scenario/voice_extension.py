"""Temporally coherent eight-call E1 scenario for the R3 voice extension."""
from __future__ import annotations

import math

import numpy as np

from e1.g704 import apply_crc4
from protocols.ss7 import isup, mtp2, mtp3
from protocols.validate import parse_stack, validate_protocol
from protocols.wire import scheduled_stream


def build_voice_scenario(conversations: list[dict], alaw: dict[str, dict[int, bytes]]) -> dict:
    requested = {"ab": [], "ba": []}
    planned = {}
    for index, conversation in enumerate(conversations):
        cic = int(conversation["cic"])
        iam = 0.40 + index * 0.11
        acm = iam + 0.08
        anm = iam + 0.16
        rel = anm + 0.15 + float(conversation["dialogue_duration_seconds"]) + 0.35
        rlc = rel + 0.08
        planned[cic] = {"IAM": iam, "ACM": acm, "ANM": anm, "REL": rel, "RLC": rlc}
        for timestamp, kind, direction in (
            (iam, 1, "ab"),
            (acm, 6, "ba"),
            (anm, 9, "ba"),
            (rel, 12, "ab"),
            (rlc, 16, "ba"),
        ):
            opc, dpc = ((1, 2) if direction == "ab" else (2, 1))
            requested[direction].append((timestamp, cic, kind, mtp3(isup(cic, kind), 5, opc=opc, dpc=dpc, sls=cic)))
    duration = int(math.ceil(max(values["RLC"] for values in planned.values()) + 0.75))
    if duration % 1:
        raise AssertionError("integer scenario duration required")
    signal_bytes = {}
    packets = []
    actual = []
    for direction in ("ab", "ba"):
        scheduled = []
        for fsn, (timestamp, cic, kind, payload) in enumerate(sorted(requested[direction])):
            scheduled.append((timestamp, mtp2(payload, fsn)))
        signal_bytes[direction], timed = scheduled_stream(scheduled, duration * 8000, 64000)
        for timestamp, packet in timed:
            parsed = parse_stack(packet)
            event = parsed["isup"]
            packets.append((timestamp, direction, packet))
            actual.append(
                {
                    "time_seconds": timestamp,
                    "direction": direction,
                    "cic": event["cic"],
                    "message": event["message"],
                    "fsn": parsed["mtp2"]["fsn"],
                }
            )
    events_by_cic = {cic: {} for cic in planned}
    for event in actual:
        events_by_cic[event["cic"]][event["message"]] = event["time_seconds"]
    frames = {}
    windows = {}
    for direction in ("ab", "ba"):
        matrix = np.full((duration * 8000, 32), 0x55, dtype=np.uint8)
        matrix[:, 1:9] = 0xD5
        matrix[:, 16] = np.frombuffer(signal_bytes[direction], np.uint8)
        matrix[:, 17:25] = 0x7E
        for conversation in conversations:
            cic = int(conversation["cic"])
            connected = events_by_cic[cic]
            start = int(round((connected["ANM"] + 0.15) * 8000))
            payload = alaw[direction][cic]
            end = start + len(payload)
            release = int(math.floor(connected["REL"] * 8000))
            if end > release:
                raise ValueError(f"{conversation['id']} {direction} exceeds REL by {end-release} samples")
            matrix[start:end, cic] = np.frombuffer(payload, np.uint8)
            windows[f"{conversation['id']}:{direction}"] = {
                "cic": cic,
                "direction": direction,
                "connected_start_seconds": connected["ANM"],
                "audio_start_seconds": start / 8000,
                "audio_end_seconds": end / 8000,
                "release_seconds": connected["REL"],
                "samples": len(payload),
            }
        matrix, _ = apply_crc4(matrix)
        frames[direction] = matrix
    protocol = validate_protocol(packets, frames)
    return {
        "duration_seconds": duration,
        "planned_events": planned,
        "actual_events": sorted(actual, key=lambda item: item["time_seconds"]),
        "audio_windows": windows,
        "frames": frames,
        "protocol_validation": protocol,
    }
