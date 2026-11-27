import shutil

import numpy as np
import pytest

from scenario.voice_extension import build_voice_scenario
from services.conversation import TELEPHONE_RATE, synthesize, telephone_filter


def _tone_amplitude(values: np.ndarray, rate: int, frequency: float) -> float:
    time = np.arange(len(values), dtype=float) / rate
    return float(abs(np.vdot(values, np.exp(2j * np.pi * frequency * time))) / len(values))


def test_telephone_filter_resamples_and_rejects_out_of_band_tones():
    source_rate = 22_050
    time = np.arange(source_rate, dtype=float) / source_rate
    source = (
        0.25 * np.sin(2 * np.pi * 100 * time)
        + 0.25 * np.sin(2 * np.pi * 1_000 * time)
        + 0.25 * np.sin(2 * np.pi * 3_700 * time)
    )
    filtered = telephone_filter(np.rint(source * 32767).astype("<i2"), source_rate).astype(float)
    assert len(filtered) == TELEPHONE_RATE
    in_band = _tone_amplitude(filtered, TELEPHONE_RATE, 1_000)
    assert in_band > 1_000
    assert _tone_amplitude(filtered, TELEPHONE_RATE, 100) < in_band / 100
    assert _tone_amplitude(filtered, TELEPHONE_RATE, 3_700) < in_band / 100


def test_espeak_ng_synthesis_is_local_mono_pcm():
    if shutil.which("espeak-ng") is None:
        pytest.skip("local eSpeak NG executable is not installed")
    rate, samples = synthesize("This is a fictional local test.", "en-gb+f3", 166, 66)
    assert rate == 22_050
    assert samples.dtype == np.dtype("<i2")
    assert len(samples) > rate // 2
    assert np.max(np.abs(samples.astype(np.int32))) > 0


def test_eight_calls_align_isup_cic_and_bidirectional_pcm():
    conversations = []
    alaw = {"ab": {}, "ba": {}}
    for cic in range(1, 9):
        samples = 1_600 + cic * 80
        conversations.append(
            {
                "id": f"conversation_{cic:02d}",
                "cic": cic,
                "dialogue_duration_seconds": samples / TELEPHONE_RATE,
            }
        )
        alaw["ab"][cic] = bytes([0xD4 - cic]) * samples
        alaw["ba"][cic] = bytes([0xC4 - cic]) * samples

    scenario = build_voice_scenario(conversations, alaw)
    protocol = scenario["protocol_validation"]
    assert protocol["verdict"] == "PASS"
    assert protocol["pcm"]["verdict"] == "PASS"
    assert protocol["packets"] == 40
    assert set(protocol["calls"]) == {str(cic) for cic in range(1, 9)}
    assert len(scenario["audio_windows"]) == 16
    for window in scenario["audio_windows"].values():
        assert window["connected_start_seconds"] < window["audio_start_seconds"]
        assert window["audio_end_seconds"] < window["release_seconds"]
        assert window["cic"] in range(1, 9)
