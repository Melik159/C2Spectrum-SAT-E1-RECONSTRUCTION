"""Finite-hypothesis synthetic classifiers used by the R2 blind challenge.

These functions deliberately abstain outside their documented catalogues.  They
are not a general RF reconnaissance receiver and never consume evaluator labels.
"""
from __future__ import annotations

import audioop
import struct
import zlib

import numpy as np

from fec.core import PATTERNS
from mpegts.core import demux_e1
from protocols.validate import parse_stack
from protocols.wire import hdlc_decode

MODULATION_COHERENCE_MIN = 0.55
MODULATION_AMPLITUDE_CV_MAX = 0.30
SYMBOL_PERIOD_SCORE_MIN = 3.0
PROFILE_B_MAGIC = b"SATE1B01"
PROFILE_B_HEADER = struct.Struct(">8sIII12x")


def modulation_features(samples: np.ndarray) -> dict[str, float]:
    values = np.asarray(samples, dtype=np.complex128).ravel()
    amplitudes = np.abs(values)
    if len(values) < 64 or not np.all(np.isfinite(values)) or float(np.mean(amplitudes)) == 0:
        raise ValueError("insufficient modulation samples")
    unit = values / np.maximum(amplitudes, np.finfo(float).eps)
    return {
        "amplitude_cv": float(np.std(amplitudes) / np.mean(amplitudes)),
        "coherence_2": float(abs(np.mean(unit**2))),
        "coherence_4": float(abs(np.mean(unit**4))),
        "coherence_8": float(abs(np.mean(unit**8))),
    }


def classify_modulation(samples: np.ndarray) -> tuple[str, dict[str, float]]:
    features = modulation_features(samples)
    if features["amplitude_cv"] > MODULATION_AMPLITUDE_CV_MAX:
        return "UNKNOWN", features
    for order, label in ((2, "BPSK"), (4, "QPSK"), (8, "8PSK")):
        if features[f"coherence_{order}"] >= MODULATION_COHERENCE_MIN:
            return label, features
    return "UNKNOWN", features


def symbol_period_features(samples: np.ndarray, candidates: tuple[int, ...] = (2, 4, 8)) -> dict[int, float]:
    values = np.asarray(samples, dtype=np.complex128).ravel()
    if len(values) < 128:
        raise ValueError("insufficient symbol-rate samples")
    differences = np.abs(np.diff(values)) ** 2
    scores = {}
    positions = np.arange(len(differences))
    for period in candidates:
        boundary = (positions + 1) % period == 0
        boundary_power = float(np.mean(differences[boundary]))
        interior_power = float(np.mean(differences[~boundary]))
        scores[period] = boundary_power / max(interior_power, np.finfo(float).eps)
    return scores


def classify_symbol_period(samples: np.ndarray, candidates: tuple[int, ...] = (2, 4, 8)) -> tuple[str, dict[int, float]]:
    scores = symbol_period_features(samples, candidates)
    period = max(scores, key=scores.get)
    if scores[period] < SYMBOL_PERIOD_SCORE_MIN:
        return "UNKNOWN", scores
    return f"SPS_{period}", scores


def classify_puncturing_rate(observed_bits: int, information_bits: int) -> tuple[str, dict[str, int]]:
    if observed_bits <= 0 or information_bits <= 0:
        raise ValueError("positive bit counts required")
    mother_bits = 2 * information_bits
    expected = {
        rate: int(np.resize(np.asarray(pattern, dtype=bool), mother_bits).sum())
        for rate, pattern in PATTERNS.items()
    }
    matches = [rate for rate, length in expected.items() if length == observed_bits]
    return (f"RATE_{matches[0]}" if len(matches) == 1 else "UNKNOWN"), expected


def classify_service(data: bytes) -> tuple[str, dict[str, float | int]]:
    if len(data) < 64:
        raise ValueError("service record too short")
    values = np.frombuffer(data, np.uint8)
    _, counts = np.unique(values, return_counts=True)
    dominant = float(counts.max() / len(values))
    if dominant >= 0.98:
        return "IDLE", {"dominant_fraction": dominant, "valid_hdlc_frames": 0, "audio_lag1": 0.0}
    packets, invalid = hdlc_decode(data)
    for packet in packets:
        try:
            parse_stack(packet)
            return "SS7", {"dominant_fraction": dominant, "valid_hdlc_frames": len(packets), "invalid_hdlc_frames": invalid, "audio_lag1": 0.0}
        except (ValueError, IndexError):
            if len(packet) >= 5 and packet[:2] == b"\xff\x03" and packet[2:4] in (b"\x00\x21", b"\x00\x57"):
                return "IP", {"dominant_fraction": dominant, "valid_hdlc_frames": len(packets), "invalid_hdlc_frames": invalid, "audio_lag1": 0.0}
    linear = np.frombuffer(audioop.alaw2lin(data, 2), dtype="<i2").astype(float)
    if np.std(linear) > 500:
        lag1 = float(np.corrcoef(linear[:-1], linear[1:])[0, 1])
    else:
        lag1 = 0.0
    features = {
        "dominant_fraction": dominant,
        "valid_hdlc_frames": len(packets),
        "invalid_hdlc_frames": invalid,
        "audio_lag1": lag1,
    }
    return ("VOICE" if lag1 >= 0.80 else "UNKNOWN"), features


def classify_transport_profile(decoded: bytes) -> tuple[str, dict[str, object]]:
    if len(decoded) >= PROFILE_B_HEADER.size and decoded[:8] == PROFILE_B_MAGIC:
        magic, sequence, length, expected_crc = PROFILE_B_HEADER.unpack(decoded[: PROFILE_B_HEADER.size])
        payload = decoded[PROFILE_B_HEADER.size : PROFILE_B_HEADER.size + length]
        valid = magic == PROFILE_B_MAGIC and length <= len(decoded) - PROFILE_B_HEADER.size and zlib.crc32(payload) == expected_crc
        if valid:
            return "PROFILE_B", {"sequence": sequence, "payload_bytes": length, "crc32_valid": True}
        return "UNKNOWN", {"profile_b_candidate": True, "crc32_valid": False}
    try:
        payload = demux_e1(decoded)
        return "PROFILE_A", {"mpeg_ts_valid": True, "e1_payload_bytes": len(payload)}
    except (ValueError, IndexError):
        return "UNKNOWN", {"mpeg_ts_valid": False}
