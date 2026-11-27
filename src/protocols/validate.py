"""Independent protocol/timeline validators beyond dissector acceptance."""
from __future__ import annotations

from collections import defaultdict

import numpy as np

from protocols.ss7 import NAMES, parse_map, read_tlvs


def _single_tlv(data: bytes) -> tuple[int, bytes]:
    values = list(read_tlvs(data))
    if len(values) != 1:
        raise ValueError("expected one top-level BER value")
    return values[0]


def parse_stack(packet: bytes) -> dict:
    """Parse the exact ITU laboratory subset without using TShark."""
    if len(packet) < 8:
        raise ValueError("short MTP2/MTP3 packet")
    li = packet[2] & 0x3F
    if li != min(len(packet) - 3, 63) or li < 3:
        raise ValueError("MTP2 length indicator")
    label = int.from_bytes(packet[4:8], "little")
    parsed = {
        "mtp2": {
            "bsn": packet[0] & 0x7F,
            "bib": packet[0] >> 7,
            "fsn": packet[1] & 0x7F,
            "fib": packet[1] >> 7,
            "li": li,
        },
        "mtp3": {
            "ni": packet[3] >> 6,
            "si": packet[3] & 0x0F,
            "dpc": label & 0x3FFF,
            "opc": (label >> 14) & 0x3FFF,
            "sls": (label >> 28) & 0x0F,
        },
    }
    service = parsed["mtp3"]["si"]
    payload = packet[8:]
    if service == 5:
        if len(payload) < 3:
            raise ValueError("short ISUP")
        cic = int.from_bytes(payload[:2], "little") & 0x0FFF
        parsed["isup"] = {"cic": cic, "timeslot": cic if 1 <= cic <= 31 else None, "type": payload[2], "message": NAMES.get(payload[2], str(payload[2]))}
    elif service == 3:
        if len(payload) < 16 or payload[0] != 0x09:
            raise ValueError("SCCP UDT subset")
        starts = [2 + payload[2], 3 + payload[3], 4 + payload[4]]
        if starts != sorted(starts) or starts[-1] >= len(payload):
            raise ValueError("SCCP pointer")
        called_len = payload[starts[0]]
        calling_len = payload[starts[1]]
        data_len = payload[starts[2]]
        called = payload[starts[0] + 1 : starts[0] + 1 + called_len]
        calling = payload[starts[1] + 1 : starts[1] + 1 + calling_len]
        tcap_raw = payload[starts[2] + 1 : starts[2] + 1 + data_len]
        if len(called) != called_len or len(calling) != calling_len or len(tcap_raw) != data_len:
            raise ValueError("SCCP parameter length")
        parsed["sccp"] = {"called": called.hex(), "calling": calling.hex(), "protocol_class": payload[1]}
        top_tag, top = _single_tlv(tcap_raw)
        if top_tag not in (0x62, 0x64):
            raise ValueError("TCAP message type")
        children = list(read_tlvs(top))
        transaction_tag = 0x48 if top_tag == 0x62 else 0x49
        transaction = next((value for tag, value in children if tag == transaction_tag), None)
        component_portion = next((value for tag, value in children if tag == 0x6C), None)
        if transaction is None or component_portion is None:
            raise ValueError("TCAP transaction/component")
        component_tag, component = _single_tlv(component_portion)
        integers = [value for tag, value in read_tlvs(component) if tag == 2]
        if not integers:
            raise ValueError("TCAP invoke id")
        operation = None

        def find_operation(blob: bytes) -> int | None:
            for tag, value in read_tlvs(blob):
                if tag == 2 and len(value) == 1 and value[0] == 0x2E:
                    return value[0]
                if tag & 0x20:
                    found = find_operation(value)
                    if found is not None:
                        return found
            return None

        operation = find_operation(component)
        parsed["tcap"] = {
            "message": "BEGIN" if top_tag == 0x62 else "END",
            "transaction_id": int.from_bytes(transaction, "big"),
            "component": "INVOKE" if component_tag == 0xA1 else "RETURN_RESULT" if component_tag == 0xA2 else hex(component_tag),
            "invoke_id": int.from_bytes(integers[0], "big"),
            "operation_code": operation,
        }
        sms = parse_map(packet)
        if sms:
            parsed["sms"] = sms
    else:
        raise ValueError(f"unsupported MTP3 service indicator {service}")
    return parsed


def validate_protocol(packets: list[tuple[float, str, bytes]], frames: dict[str, np.ndarray] | None = None) -> dict:
    """Validate SS7 state, transactions and optional PCM circuit occupancy."""
    errors = []
    stacks = []
    fsn_expected: dict[tuple[int, int], int] = {}
    calls: dict[int, dict] = {}
    transactions: dict[int, dict] = {}
    sms_messages = []
    transitions = {
        "IDLE": {"IAM": "SETUP"},
        "SETUP": {"ACM": "ALERTING", "REL": "RELEASING"},
        "ALERTING": {"ANM": "CONNECTED", "REL": "RELEASING"},
        "CONNECTED": {"REL": "RELEASING"},
        "RELEASING": {"RLC": "IDLE"},
    }
    for timestamp, direction, packet in sorted(packets, key=lambda item: item[0]):
        try:
            stack = parse_stack(packet)
        except (ValueError, IndexError) as exc:
            errors.append({"time": timestamp, "direction": direction, "error": str(exc)})
            continue
        stack.update(time_seconds=timestamp, direction=direction)
        stacks.append(stack)
        route = (stack["mtp3"]["opc"], stack["mtp3"]["dpc"])
        fsn = stack["mtp2"]["fsn"]
        if route in fsn_expected and fsn != fsn_expected[route]:
            errors.append({"time": timestamp, "error": "MTP2 FSN discontinuity", "route": route, "expected": fsn_expected[route], "actual": fsn})
        fsn_expected[route] = (fsn + 1) & 0x7F
        if "isup" in stack:
            event = stack["isup"]
            cic = event["cic"]
            call = calls.setdefault(cic, {"state": "IDLE", "events": [], "origin": None, "connected": None, "intervals": []})
            message = event["message"]
            if message not in transitions.get(call["state"], {}):
                errors.append({"time": timestamp, "cic": cic, "state": call["state"], "message": message, "error": "invalid ISUP transition"})
                continue
            if message == "IAM":
                call["origin"] = route
            elif message in ("ACM", "ANM", "RLC") and call["origin"] and route != tuple(reversed(call["origin"])):
                errors.append({"time": timestamp, "cic": cic, "message": message, "error": "invalid backward direction"})
            if message == "ANM":
                call["connected"] = timestamp
            if message == "REL" and call["connected"] is not None:
                call["intervals"].append((call["connected"], timestamp))
                call["connected"] = None
            call["events"].append({"time": timestamp, "direction": direction, "message": message, "route": route})
            call["state"] = transitions[call["state"]][message]
        elif "tcap" in stack:
            tcap = stack["tcap"]
            transaction_id = tcap["transaction_id"]
            if tcap["message"] == "BEGIN":
                if transaction_id in transactions:
                    errors.append({"time": timestamp, "transaction": transaction_id, "error": "duplicate TCAP BEGIN"})
                transactions[transaction_id] = {"begin": stack, "end": None}
                if tcap["component"] != "INVOKE" or tcap["operation_code"] != 0x2E or "sms" not in stack:
                    errors.append({"time": timestamp, "transaction": transaction_id, "error": "invalid MAP mo-ForwardSM invoke"})
                elif "sms" in stack:
                    sms_messages.append(stack["sms"])
            else:
                transaction = transactions.get(transaction_id)
                if not transaction:
                    errors.append({"time": timestamp, "transaction": transaction_id, "error": "TCAP END without BEGIN"})
                else:
                    transaction["end"] = stack
                    if route != tuple(reversed((transaction["begin"]["mtp3"]["opc"], transaction["begin"]["mtp3"]["dpc"]))):
                        errors.append({"time": timestamp, "transaction": transaction_id, "error": "TCAP response route"})
                    if tcap["component"] != "RETURN_RESULT" or tcap["operation_code"] != 0x2E:
                        errors.append({"time": timestamp, "transaction": transaction_id, "error": "MAP result component"})
    for cic, call in calls.items():
        if call["state"] != "IDLE":
            errors.append({"cic": cic, "state": call["state"], "error": "circuit not released"})
    for transaction_id, transaction in transactions.items():
        if transaction["end"] is None:
            errors.append({"transaction": transaction_id, "error": "open TCAP transaction"})
    concat = defaultdict(list)
    for sms in sms_messages:
        if sms["concat"]:
            concat[sms["concat"]["reference"]].append(sms["concat"])
    for reference, parts in concat.items():
        total = parts[0]["total"]
        if sorted(part["part"] for part in parts) != list(range(1, total + 1)):
            errors.append({"reference": reference, "error": "incomplete concatenated SMS"})

    pcm = {"checked": False, "verdict": "NOT_VERIFIABLE", "circuits": {}}
    if frames is not None:
        pcm = {"checked": True, "verdict": "PASS", "circuits": {}}
        for cic in range(1, 9):
            intervals = calls.get(cic, {}).get("intervals", [])
            circuit_result = {"connected_intervals": intervals, "directions": {}}
            for direction, matrix in frames.items():
                values = np.asarray(matrix)[:, cic]
                permitted = np.zeros(len(values), dtype=bool)
                for start, end in intervals:
                    permitted[int(round(start * 8000)) : int(round(end * 8000))] = True
                outside_silent = bool(np.all(values[~permitted] == 0xD5))
                inside_active = bool(np.any(values[permitted] != 0xD5)) if permitted.any() else True
                circuit_result["directions"][direction] = {"outside_silent": outside_silent, "inside_active": inside_active}
                if not outside_silent or not inside_active:
                    pcm["verdict"] = "FAIL"
                    errors.append({"cic": cic, "direction": direction, "error": "PCM/circuit occupancy mismatch"})
            pcm["circuits"][str(cic)] = circuit_result
    result = {
        "packets": len(packets),
        "parsed_packets": len(stacks),
        "calls": {str(cic): call for cic, call in calls.items()},
        "transactions": {
            str(key): {
                "begin_time": value["begin"]["time_seconds"],
                "end_time": value["end"]["time_seconds"] if value["end"] else None,
                "sms": value["begin"].get("sms"),
            }
            for key, value in transactions.items()
        },
        "sms_count": len(sms_messages),
        "concatenated_references": {str(key): sorted(part["part"] for part in value) for key, value in concat.items()},
        "pcm": pcm,
        "errors": errors,
    }
    result["verdict"] = "PASS" if not errors else "FAIL"
    return result
