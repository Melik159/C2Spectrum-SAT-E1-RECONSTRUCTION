import audioop
import zlib

import numpy as np

from framing.burst import HEADER, MAGIC
from mpegts.core import mux_e1
from protocols.ss7 import isup, mtp2, mtp3
from protocols.wire import hdlc_stream
from receiver.blind import (
    classify_modulation,
    classify_puncturing_rate,
    classify_service,
    classify_symbol_period,
    classify_transport_profile,
)


def test_finite_modulation_and_symbol_period_classifiers():
    rng = np.random.default_rng(11)
    qpsk = np.exp(1j * (np.pi / 4 + rng.integers(0, 4, 2048) * np.pi / 2))
    assert classify_modulation(qpsk)[0] == "QPSK"
    rectangular = np.repeat(np.where(rng.integers(0, 2, 1024), 1.0, -1.0).astype(complex), 4)
    assert classify_symbol_period(rectangular)[0] == "SPS_4"


def test_rate_service_and_profile_classifiers():
    prediction, expected = classify_puncturing_rate(1600, 1200)
    assert expected["3/4"] == 1600 and prediction == "RATE_3/4"
    ss7 = hdlc_stream([mtp2(mtp3(isup(1, 1), 5), 0)], 512)
    assert classify_service(ss7)[0] == "SS7"
    samples = (np.sin(2 * np.pi * 400 * np.arange(512) / 8000) * 7000).astype("<i2")
    assert classify_service(audioop.lin2alaw(samples.tobytes(), 2))[0] == "VOICE"
    transport = mux_e1(bytes(range(256)) * 3)
    assert classify_transport_profile(transport)[0] == "PROFILE_A"
    payload = b"independent-profile-b"
    framed = HEADER.pack(MAGIC, 7, len(payload), zlib.crc32(payload)) + payload
    assert classify_transport_profile(framed)[0] == "PROFILE_B"
