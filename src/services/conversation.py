"""Local synthetic conversation generation for the isolated R3 voice extension.

The engine is eSpeak NG formant synthesis.  No recording, speaker embedding,
network request, cloud service or voice clone is used.
"""
from __future__ import annotations

import audioop
import io
import json
import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, resample_poly, sosfiltfilt

TELEPHONE_RATE = 8_000
TELEPHONE_BAND = (300.0, 3_400.0)


def read_wav_bytes(data: bytes) -> tuple[int, np.ndarray]:
    with wave.open(io.BytesIO(data), "rb") as handle:
        if handle.getnchannels() != 1 or handle.getsampwidth() != 2:
            raise ValueError("eSpeak output must be mono signed 16-bit PCM")
        rate = handle.getframerate()
        samples = np.frombuffer(handle.readframes(handle.getnframes()), dtype="<i2").copy()
    return rate, samples


def write_wav(path: Path, samples: np.ndarray, rate: int = TELEPHONE_RATE) -> None:
    values = np.asarray(samples, dtype="<i2")
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setparams((1, 2, int(rate), 0, "NONE", "not compressed"))
        handle.writeframes(values.tobytes())


def synthesize(text: str, voice: str, rate: int, pitch: int) -> tuple[int, np.ndarray]:
    command = [
        "espeak-ng",
        "-D",
        "-z",
        "--stdin",
        "--stdout",
        "-b",
        "1",
        "-v",
        voice,
        "-s",
        str(rate),
        "-p",
        str(pitch),
        "-a",
        "110",
    ]
    completed = subprocess.run(command, input=text.encode("utf-8"), capture_output=True, check=True)
    return read_wav_bytes(completed.stdout)


def telephone_filter(samples: np.ndarray, source_rate: int) -> np.ndarray:
    """Band-limit to 300–3400 Hz, resample to 8 kHz and return PCM16."""
    values = np.asarray(samples, dtype=np.float64) / 32768.0
    sos = butter(6, TELEPHONE_BAND, btype="bandpass", fs=source_rate, output="sos")
    filtered = sosfiltfilt(sos, values)
    divisor = math.gcd(source_rate, TELEPHONE_RATE)
    filtered = resample_poly(filtered, TELEPHONE_RATE // divisor, source_rate // divisor)
    # Enforce the requested band after rational resampling as well.
    sos_8k = butter(6, TELEPHONE_BAND, btype="bandpass", fs=TELEPHONE_RATE, output="sos")
    filtered = sosfiltfilt(sos_8k, filtered)
    peak = float(np.max(np.abs(filtered))) if len(filtered) else 0.0
    if peak:
        filtered *= min(1.0, 0.58 / peak)
    return np.clip(np.rint(filtered * 32767.0), -32768, 32767).astype("<i2")


def _place(target: np.ndarray, start: int, source: np.ndarray) -> None:
    end = start + len(source)
    if start < 0 or end > len(target):
        raise ValueError("conversation waveform does not fit its scheduled clip")
    target[start:end] = source


def build_conversations(config_path: Path, output_root: Path) -> tuple[list[dict], dict[str, dict[int, bytes]]]:
    """Synthesize, filter and A-law encode the frozen dialogue corpus."""
    config = json.loads(config_path.read_text())
    conversations = []
    alaw_by_direction: dict[str, dict[int, bytes]] = {"ab": {}, "ba": {}}
    markdown = [
        "# Dialogues fictifs originaux — extension vocale R3",
        "",
        "Corpus privé entièrement synthétique. Aucun locuteur réel, clonage vocal, service cloud ou communication externe.",
        "",
    ]
    for definition in config["conversations"]:
        item = json.loads(json.dumps(definition))
        cursor = 0.0
        native_rate = None
        rendered = []
        for turn_index, turn in enumerate(item["turns"]):
            speaker = item[f"speaker_{turn['speaker']}"]
            source_rate, source = synthesize(turn["text"], speaker["voice"], speaker["rate"], speaker["pitch"])
            if native_rate is None:
                native_rate = source_rate
            if source_rate != native_rate:
                raise ValueError("inconsistent eSpeak sample rate")
            telephone = telephone_filter(source, source_rate)
            turn.update(
                {
                    "turn_index": turn_index,
                    "direction": "ab" if turn["speaker"] == "a" else "ba",
                    "start_seconds": cursor,
                    "speech_duration_seconds": len(telephone) / TELEPHONE_RATE,
                    "source_samples": len(source),
                    "telephone_samples": len(telephone),
                }
            )
            rendered.append((turn, source, telephone))
            cursor += len(telephone) / TELEPHONE_RATE + float(turn["silence_after_seconds"])
        item["dialogue_duration_seconds"] = cursor
        item["native_sample_rate_hz"] = native_rate
        total_8k = int(math.ceil(cursor * TELEPHONE_RATE))
        total_native = int(math.ceil(cursor * native_rate))
        for direction in ("ab", "ba"):
            source_mix = np.zeros(total_native, dtype="<i2")
            telephone_mix = np.zeros(total_8k, dtype="<i2")
            for turn, source, telephone in rendered:
                if turn["direction"] != direction:
                    continue
                _place(source_mix, int(round(turn["start_seconds"] * native_rate)), source)
                _place(telephone_mix, int(round(turn["start_seconds"] * TELEPHONE_RATE)), telephone)
            stem = f"{item['id']}_{direction}"
            write_wav(output_root / "generated_wav" / f"{stem}_source.wav", source_mix, native_rate)
            write_wav(output_root / "reference_wav" / f"{stem}_telephone.wav", telephone_mix, TELEPHONE_RATE)
            encoded = audioop.lin2alaw(telephone_mix.tobytes(), 2)
            (output_root / "reference_alaw").mkdir(parents=True, exist_ok=True)
            (output_root / "reference_alaw" / f"{stem}.alaw").write_bytes(encoded)
            decoded = np.frombuffer(audioop.alaw2lin(encoded, 2), dtype="<i2")
            write_wav(output_root / "reference_wav" / f"{stem}_alaw_decoded.wav", decoded, TELEPHONE_RATE)
            alaw_by_direction[direction][item["cic"]] = encoded
        markdown.extend([f"## {item['id']} — CIC {item['cic']} — {item['language']}", ""])
        for turn in item["turns"]:
            voice = item[f"speaker_{turn['speaker']}"]["voice"]
            markdown.append(
                f"- {turn['start_seconds']:.3f} s — locuteur {turn['speaker'].upper()} ({voice}) : {turn['text']}"
            )
            markdown.append(f"  Silence suivant : {turn['silence_after_seconds']:.2f} s.")
        markdown.append("")
        conversations.append(item)
    output_root.mkdir(parents=True, exist_ok=True)
    (output_root / "dialogues_original.md").write_text("\n".join(markdown).rstrip() + "\n")
    (output_root / "dialogues_timing.json").write_text(json.dumps(conversations, indent=2, ensure_ascii=False) + "\n")
    return conversations, alaw_by_direction


def build_reference_signals(output_root: Path) -> dict:
    """Keep DTMF and laboratory tones as separate complementary references."""
    rate = TELEPHONE_RATE
    dtmf_pairs = [(697, 1209, "1"), (697, 1336, "2"), (697, 1477, "3"), (697, 1633, "A")]
    pieces = []
    for low, high, _ in dtmf_pairs:
        t = np.arange(int(0.16 * rate)) / rate
        tone = 0.20 * np.sin(2 * np.pi * low * t) + 0.20 * np.sin(2 * np.pi * high * t)
        pieces.extend([tone, np.zeros(int(0.08 * rate))])
    dtmf = np.clip(np.rint(np.concatenate(pieces) * 32767), -32768, 32767).astype("<i2")
    t = np.arange(rate) / rate
    tones = np.concatenate(
        [
            0.25 * np.sin(2 * np.pi * 425 * t),
            np.zeros(rate // 2),
            0.20 * np.sin(2 * np.pi * 1_000 * t),
            np.zeros(rate // 2),
            0.16 * np.sin(2 * np.pi * 440 * t),
        ]
    )
    tones = np.clip(np.rint(tones * 32767), -32768, 32767).astype("<i2")
    directory = output_root / "reference_signals"
    write_wav(directory / "dtmf_123A.wav", dtmf, rate)
    write_wav(directory / "test_tones_425_1000_440.wav", tones, rate)
    (directory / "dtmf_123A.alaw").write_bytes(audioop.lin2alaw(dtmf.tobytes(), 2))
    (directory / "test_tones_425_1000_440.alaw").write_bytes(audioop.lin2alaw(tones.tobytes(), 2))
    receipt = {
        "dtmf_sequence": [name for _, _, name in dtmf_pairs],
        "dtmf_frequencies_hz": [[low, high] for low, high, _ in dtmf_pairs],
        "test_tones_hz": [425, 1000, 440],
        "sample_rate_hz": rate,
        "role": "complementary references; not substituted for the eight conversations",
    }
    (directory / "signals.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt
