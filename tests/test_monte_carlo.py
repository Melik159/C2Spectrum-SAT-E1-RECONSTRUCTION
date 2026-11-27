import math

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from r2_monte_carlo import interval, simulate


def test_exact_interval_contains_observation():
    low, high = interval(0, 1000)
    assert low == 0 and 0 < high < 0.01
    low, high = interval(500, 1000)
    assert low < 0.5 < high


def test_high_snr_concatenated_chain():
    row = simulate(14, 20261127)
    assert row["pre_fec_bit_errors"] >= 0
    assert row["post_inner_bit_errors"] == 0
    assert row["post_outer_bit_errors"] == 0
    assert row["rs_failed_blocks"] == 0
    assert row["e1_frames_recovered"] == row["e1_frames"]
    assert row["crc4_errors"] == 0
    assert row["services_recovered"] == row["services"]
    expected = 0.5 * math.erfc(math.sqrt(10 ** (14 / 10) / 2))
    assert abs(row["theoretical_uncoded_qpsk_ber"] - expected) < 1e-15
