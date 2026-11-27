#!/usr/bin/env python3
"""Reproducible R2 Monte-Carlo qualification with independent seeds."""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import numpy as np
from reedsolo import ReedSolomonError
from scipy.special import erfc
from scipy.stats import beta, t

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from e1.g704 import apply_crc4, crc4_smf, monitor, received_crc
from fec.core import conv_encode, depuncture, puncture, rs_decode, rs_encode, viterbi
from modulation.qpsk import mapping

SNR_POINTS = (-2, 0, 2, 4, 6, 8)
SEEDS = tuple(20261127 + index * 7919 for index in range(96))
RATE = "3/4"
RS_BLOCKS = 8
PAYLOAD_BYTES = RS_BLOCKS * 188
# Each record stays inside TS1..TS31 of one E1 frame.  It therefore cannot
# overwrite TS0 framing/CRC-4 bits after apply_crc4() has built them.
SERVICE_SLICES = ((65, 89), (321, 345), (641, 665), (961, 985))


def interval(errors: int, total: int) -> tuple[float, float]:
    if not total:
        return (math.nan, math.nan)
    low = 0.0 if errors == 0 else float(beta.ppf(0.025, errors, total - errors + 1))
    high = 1.0 if errors == total else float(beta.ppf(0.975, errors + 1, total - errors))
    return low, high


def mean_interval(values: list[float]) -> tuple[float, float, float]:
    values = np.asarray(values, dtype=float)
    mean = float(np.mean(values))
    if len(values) < 2:
        return mean, mean, mean
    half = float(t.ppf(0.975, len(values) - 1) * np.std(values, ddof=1) / np.sqrt(len(values)))
    return mean, mean - half, mean + half


def make_payload(seed: int) -> tuple[bytes, list[bytes]]:
    rng = np.random.default_rng(seed ^ 0xE1704)
    frames = rng.integers(0, 256, (47, 32), dtype=np.uint8)
    payload = bytearray(frames.tobytes())
    services = []
    for index, (left, right) in enumerate(SERVICE_SLICES):
        record = (f"R2S{index}:".encode() + rng.bytes(right - left)).ljust(right - left, b"\x00")[: right - left]
        payload[left:right] = record
        services.append(bytes(record))
    # Protect the final service-bearing bytes, not the pre-insertion random
    # corpus.  This ordering is part of the qualification evidence.
    frames = np.frombuffer(payload, np.uint8).reshape(47, 32).copy()
    crc_frames, _ = apply_crc4(frames[:32])
    frames[:32] = crc_frames
    return frames.tobytes(), services


def simulate(esn0_db: float, seed: int) -> dict:
    payload, services = make_payload(seed)
    outer = rs_encode(payload)
    bits = np.unpackbits(np.frombuffer(outer, np.uint8))
    tail = 7  # six termination bits plus one parity-alignment bit for QPSK at rate 3/4
    terminated = np.r_[bits, np.zeros(tail, dtype=np.uint8)]
    mother = conv_encode(terminated)
    transmitted = puncture(mother, RATE)
    symbols = mapping(transmitted)
    rng = np.random.default_rng(seed)
    n0 = 10 ** (-esn0_db / 10)
    noise = np.sqrt(n0 / 2) * (rng.normal(size=len(symbols)) + 1j * rng.normal(size=len(symbols)))
    received = symbols + noise
    decisions = np.column_stack((received.real < 0, received.imag < 0)).astype(np.uint8).ravel()
    pre_errors = int(np.count_nonzero(decisions != transmitted))
    symbol_errors = int(np.count_nonzero(np.any(decisions.reshape(-1, 2) != transmitted.reshape(-1, 2), axis=1)))
    evm = float(np.sqrt(np.mean(np.abs(received - symbols) ** 2) / np.mean(np.abs(symbols) ** 2)))
    metrics = np.column_stack((received.real, received.imag)).ravel()
    decoded = viterbi(depuncture(metrics, len(terminated), RATE))[:-tail]
    inner_errors = int(np.count_nonzero(decoded != bits))
    received_outer = np.packbits(decoded).tobytes()
    recovered = bytearray()
    failed_blocks = 0
    corrected_symbols = 0
    for block in range(RS_BLOCKS):
        coded = received_outer[block * 204 : (block + 1) * 204]
        expected = payload[block * 188 : (block + 1) * 188]
        try:
            message, corrected = rs_decode(coded)
            corrected_symbols += corrected
            if message != expected:
                failed_blocks += 1
            recovered.extend(message)
        except ReedSolomonError:
            failed_blocks += 1
            recovered.extend(bytes(188))
    recovered = bytes(recovered)
    outer_errors = int(np.unpackbits(np.bitwise_xor(np.frombuffer(recovered, np.uint8), np.frombuffer(payload, np.uint8))).sum())
    reference_frames = np.frombuffer(payload, np.uint8).reshape(47, 32)
    recovered_frames = np.frombuffer(recovered, np.uint8).reshape(47, 32)
    frame_success = int(np.all(reference_frames == recovered_frames, axis=1).sum())
    crc = monitor(recovered_frames[:32])
    crc_uncheckable = 0
    crc_errors = 0
    for start in range(0, 24, 8):
        pair = recovered_frames[start : start + 16]
        fas_ok = all((int(pair[index, 0]) & 0x7F) == 0x1B for index in range(0, 16, 2))
        nfas_ok = all((int(pair[index, 0]) & 0x40) != 0 for index in range(1, 16, 2))
        checkable = fas_ok and nfas_ok
        crc_uncheckable += not checkable
        crc_errors += (not checkable) or crc4_smf(pair[:8]) != received_crc(pair[8:])
    service_success = sum(recovered[left:right] == expected for (left, right), expected in zip(SERVICE_SLICES, services))
    theory_ber = float(0.5 * erfc(np.sqrt(10 ** (esn0_db / 10) / 2)))
    theory_ser = float(1 - (1 - theory_ber) ** 2)
    overall_rate = (188 / 204) * (3 / 4)
    return {
        "esn0_db": esn0_db,
        "ebn0_information_db": esn0_db - 10 * np.log10(2 * overall_rate),
        "seed": seed,
        "coded_bits": len(transmitted),
        "pre_fec_bit_errors": pre_errors,
        "pre_fec_ber": pre_errors / len(transmitted),
        "symbols": len(symbols),
        "symbol_errors": symbol_errors,
        "ser": symbol_errors / len(symbols),
        "evm_rms": evm,
        "inner_bits": len(bits),
        "post_inner_bit_errors": inner_errors,
        "post_inner_ber": inner_errors / len(bits),
        "payload_bits": len(payload) * 8,
        "post_outer_bit_errors": outer_errors,
        "post_outer_ber": outer_errors / (len(payload) * 8),
        "rs_blocks": RS_BLOCKS,
        "rs_failed_blocks": failed_blocks,
        "rs_corrected_symbols": corrected_symbols,
        "e1_frames": 47,
        "e1_frames_recovered": frame_success,
        "crc4_blocks": crc["crc_checks"],
        # A CRC result without recoverable E1 alignment is not accepted as a
        # successful check (an all-zero failed RS block otherwise matches by
        # accident).  Keep the uncheckable count separately as audit evidence.
        "crc4_errors": crc_errors,
        "crc4_uncheckable": crc_uncheckable,
        "services": len(services),
        "services_recovered": service_success,
        "theoretical_uncoded_qpsk_ber": theory_ber,
        "theoretical_uncoded_qpsk_ser": theory_ser,
        "theoretical_evm_rms": float(np.sqrt(n0)),
    }


def aggregate(trials: list[dict]) -> list[dict]:
    rows = []
    for snr in SNR_POINTS:
        group = [row for row in trials if row["esn0_db"] == snr]
        totals = {}
        pairs = {
            "pre_fec": ("pre_fec_bit_errors", "coded_bits"),
            "post_inner": ("post_inner_bit_errors", "inner_bits"),
            "post_outer": ("post_outer_bit_errors", "payload_bits"),
            "ser": ("symbol_errors", "symbols"),
            "block_failure": ("rs_failed_blocks", "rs_blocks"),
            "frame_failure": (None, "e1_frames"),
            "crc4_error": ("crc4_errors", "crc4_blocks"),
            "service_failure": (None, "services"),
        }
        for name, (error_key, total_key) in pairs.items():
            total = sum(row[total_key] for row in group)
            if name == "frame_failure":
                errors = total - sum(row["e1_frames_recovered"] for row in group)
            elif name == "service_failure":
                errors = total - sum(row["services_recovered"] for row in group)
            else:
                errors = sum(row[error_key] for row in group)
            low, high = interval(errors, total)
            totals[name] = {"errors": errors, "total": total, "rate": errors / total, "ci95_low": low, "ci95_high": high}
        evm_mean, evm_low, evm_high = mean_interval([row["evm_rms"] for row in group])
        observed_frame_recovery = 1 - totals["frame_failure"]["rate"]
        observed_service_recovery = 1 - totals["service_failure"]["rate"]
        theory_ber = group[0]["theoretical_uncoded_qpsk_ber"]
        rows.append(
            {
                "esn0_db": snr,
                "ebn0_information_db": group[0]["ebn0_information_db"],
                "seed_count": len(group),
                "seeds": ";".join(str(row["seed"]) for row in group),
                "pre_fec_ber": totals["pre_fec"]["rate"],
                "pre_fec_ber_ci95_low": totals["pre_fec"]["ci95_low"],
                "pre_fec_ber_ci95_high": totals["pre_fec"]["ci95_high"],
                "theoretical_uncoded_qpsk_ber": theory_ber,
                "pre_fec_theory_relative_error": abs(totals["pre_fec"]["rate"] - theory_ber) / theory_ber,
                "pre_fec_theory_within_ci95": totals["pre_fec"]["ci95_low"] <= theory_ber <= totals["pre_fec"]["ci95_high"],
                "post_inner_ber": totals["post_inner"]["rate"],
                "post_inner_ber_ci95_low": totals["post_inner"]["ci95_low"],
                "post_inner_ber_ci95_high": totals["post_inner"]["ci95_high"],
                "post_outer_ber": totals["post_outer"]["rate"],
                "post_outer_ber_ci95_low": totals["post_outer"]["ci95_low"],
                "post_outer_ber_ci95_high": totals["post_outer"]["ci95_high"],
                "ser": totals["ser"]["rate"],
                "ser_ci95_low": totals["ser"]["ci95_low"],
                "ser_ci95_high": totals["ser"]["ci95_high"],
                "theoretical_uncoded_qpsk_ser": group[0]["theoretical_uncoded_qpsk_ser"],
                "evm_rms_mean": evm_mean,
                "evm_rms_ci95_low": evm_low,
                "evm_rms_ci95_high": evm_high,
                "theoretical_evm_rms": group[0]["theoretical_evm_rms"],
                "rs_block_failure_rate": totals["block_failure"]["rate"],
                "rs_block_failure_ci95_low": totals["block_failure"]["ci95_low"],
                "rs_block_failure_ci95_high": totals["block_failure"]["ci95_high"],
                "e1_frame_recovery_rate": observed_frame_recovery,
                "e1_frame_failure_ci95_low": totals["frame_failure"]["ci95_low"],
                "e1_frame_failure_ci95_high": totals["frame_failure"]["ci95_high"],
                "crc4_error_rate": totals["crc4_error"]["rate"],
                "crc4_error_ci95_low": totals["crc4_error"]["ci95_low"],
                "crc4_error_ci95_high": totals["crc4_error"]["ci95_high"],
                "service_recovery_rate": observed_service_recovery,
                "service_failure_ci95_low": totals["service_failure"]["ci95_low"],
                "service_failure_ci95_high": totals["service_failure"]["ci95_high"],
                "observed_operating_point": observed_frame_recovery >= 0.99
                and observed_service_recovery >= 0.99
                and totals["block_failure"]["rate"] <= 0.01,
                "confidence_qualified_operating_point": totals["frame_failure"]["ci95_high"] <= 0.01
                and totals["service_failure"]["ci95_high"] <= 0.01
                and totals["block_failure"]["ci95_high"] <= 0.01,
            }
        )
    return rows


def figures(rows: list[dict]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Inter", "Noto Sans", "DejaVu Sans"],
            "svg.hashsalt": "SAT-E1-R2-MONTE-CARLO",
            "axes.prop_cycle": plt.cycler(color=["#D01F26", "#080C0D", "#3A3F44", "#858B8F"]),
            "svg.fonttype": "none",
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    )
    x = np.array([row["esn0_db"] for row in rows])
    floor = lambda values: np.maximum(np.asarray(values), 1e-7)
    def clean_svg(path: Path) -> None:
        path.write_text("\n".join(line.rstrip() for line in path.read_text().splitlines()) + "\n")
    plt.figure(figsize=(7, 4))
    plt.semilogy(x, floor([row["pre_fec_ber"] for row in rows]), "o-", label="Measured pre-FEC BER")
    plt.semilogy(x, floor([row["post_inner_ber"] for row in rows]), "o-", label="Measured post-Viterbi BER")
    plt.semilogy(x, floor([row["post_outer_ber"] for row in rows]), "o-", label="Measured post-RS BER")
    plt.semilogy(x, [row["theoretical_uncoded_qpsk_ber"] for row in rows], "--", label="QPSK AWGN theory (uncoded)")
    plt.xlabel("Es/N0 (dB)")
    plt.ylabel("BER (zero measurements shown at 1e-7 floor)")
    plt.legend()
    plt.tight_layout()
    path = ROOT / "figures/r2_ber_theory.svg"
    plt.savefig(path, metadata={"Date": None})
    plt.close()
    clean_svg(path)
    with (ROOT / "figures/r2_ber_theory.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["esn0_db", "pre_fec_ber", "post_inner_ber", "post_outer_ber", "theoretical_uncoded_qpsk_ber"])
        writer.writeheader()
        writer.writerows({key: row[key] for key in writer.fieldnames} for row in rows)
    plt.figure(figsize=(7, 4))
    plt.plot(x, [row["ser"] for row in rows], "o-", label="Measured SER")
    plt.plot(x, [row["theoretical_uncoded_qpsk_ser"] for row in rows], "--", label="QPSK AWGN theory")
    plt.plot(x, [row["evm_rms_mean"] for row in rows], "s-", label="Measured RMS EVM")
    plt.plot(x, [row["theoretical_evm_rms"] for row in rows], ":", label="AWGN RMS EVM theory")
    plt.xlabel("Es/N0 (dB)")
    plt.ylabel("Rate / normalized RMS")
    plt.legend()
    plt.tight_layout()
    path = ROOT / "figures/r2_ser_evm_theory.svg"
    plt.savefig(path, metadata={"Date": None})
    plt.close()
    clean_svg(path)
    with (ROOT / "figures/r2_ser_evm_theory.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["esn0_db", "ser", "theoretical_uncoded_qpsk_ser", "evm_rms_mean", "evm_rms_ci95_low", "evm_rms_ci95_high", "theoretical_evm_rms"])
        writer.writeheader()
        writer.writerows({key: row[key] for key in writer.fieldnames} for row in rows)


def main() -> None:
    trials = [simulate(snr, seed) for snr in SNR_POINTS for seed in SEEDS]
    rows = aggregate(trials)
    with (ROOT / "results/r2_monte_carlo_trials.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(trials[0]))
        writer.writeheader()
        writer.writerows(trials)
    with (ROOT / "R2_MONTE_CARLO_RESULTS.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    observed_limit = next((row["esn0_db"] for row in rows if row["observed_operating_point"]), None)
    qualified_limit = next((row["esn0_db"] for row in rows if row["confidence_qualified_operating_point"]), None)
    summary = {
        "snr_points": list(SNR_POINTS),
        "seeds": list(SEEDS),
        "trials": len(trials),
        "rs_blocks_per_trial": RS_BLOCKS,
        "observed_operating_limit_esn0_db": observed_limit,
        "confidence_qualified_operating_limit_esn0_db": qualified_limit,
        "operating_criterion": "E1/service failure and RS block-failure 95% upper confidence bounds <=0.01",
        "confidence_method": "Clopper-Pearson exact binomial; Student-t across seeds for EVM",
        "theory_scope": "uncoded coherent Gray QPSK in complex AWGN only",
        "theory_comparison": {
            "max_pre_fec_ber_relative_error": max(row["pre_fec_theory_relative_error"] for row in rows),
            "max_ser_relative_error": max(abs(row["ser"] - row["theoretical_uncoded_qpsk_ser"]) / row["theoretical_uncoded_qpsk_ser"] for row in rows),
            "max_evm_relative_error": max(abs(row["evm_rms_mean"] - row["theoretical_evm_rms"]) / row["theoretical_evm_rms"] for row in rows),
            "predeclared_relative_tolerance": 0.02,
            "verdict": "PASS" if max(row["pre_fec_theory_relative_error"] for row in rows) <= 0.02 else "FAIL",
            "snr_points_with_theory_inside_ci95": sum(row["pre_fec_theory_within_ci95"] for row in rows),
            "snr_points_total": len(rows),
            "note": "same seed list is paired across SNR; seed streams are independent within each point",
        },
        "verdict": "PASS" if qualified_limit is not None else "PARTIAL",
        "qualification_scope": "finite synthetic Monte-Carlo; confidence bounds do not establish hardware or general blind performance",
    }
    (ROOT / "results/r2_monte_carlo_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    figures(rows)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
