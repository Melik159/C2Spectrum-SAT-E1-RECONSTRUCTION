"""ETSI EN 300 421 component implementation for the distinct R2 profile A.

This module implements the MPEG-TS-facing coding sequence.  It does not claim
RF conformance, IF characteristics, receiver lock performance or certification.
"""
from __future__ import annotations

from collections import deque

import numpy as np
from scipy.signal import upfirdn, lfilter

from fec.core import PATTERNS, rs_encode
from modulation.qpsk import mapping, rrc


def _prbs_bits(count: int) -> np.ndarray:
    """EN 300 421 figure 2 sequence, initial register 100101010000000."""
    register = 0x4A80
    output = np.empty(count, dtype=np.uint8)
    for index in range(count):
        feedback = ((register >> 0) ^ (register >> 1)) & 1
        register = (register >> 1) | (feedback << 14)
        output[index] = feedback
    return output


def _disperse_group(group: bytes, inverse: bool) -> bytes:
    if len(group) != 8 * 188:
        raise ValueError("DVB-S randomizer requires exactly eight TS packets")
    source = bytearray(group)
    expected_first = 0xB8 if inverse else 0x47
    if source[0] != expected_first or any(source[packet * 188] != 0x47 for packet in range(1, 8)):
        raise ValueError("DVB-S transport sync pattern")
    output = bytearray(len(source))
    output[0] = 0x47 if inverse else 0xB8
    prbs = _prbs_bits(1503 * 8)
    cursor = 0
    for packet in range(8):
        for byte_index in range(188):
            absolute = packet * 188 + byte_index
            if packet == 0 and byte_index == 0:
                continue
            mask = np.packbits(prbs[cursor : cursor + 8]).item()
            cursor += 8
            if byte_index == 0:
                output[absolute] = source[absolute]
            else:
                output[absolute] = source[absolute] ^ mask
    return bytes(output)


def energy_disperse(stream: bytes) -> bytes:
    if len(stream) % (8 * 188):
        raise ValueError("DVB-S energy dispersal is aligned to eight TS packets")
    return b"".join(_disperse_group(stream[offset : offset + 1504], False) for offset in range(0, len(stream), 1504))


def energy_restore(stream: bytes) -> bytes:
    if len(stream) % (8 * 188):
        raise ValueError("DVB-S energy restoration is aligned to eight TS packets")
    return b"".join(_disperse_group(stream[offset : offset + 1504], True) for offset in range(0, len(stream), 1504))


class ConvolutionalInterleaver:
    """Continuous Forney I=12, M=17 byte convolutional interleaver."""

    def __init__(self, inverse: bool = False):
        delays = [17 * (11 - branch if inverse else branch) for branch in range(12)]
        self.queues = [deque([0] * delay) for delay in delays]
        self.position = 0

    def process(self, data: bytes) -> bytes:
        output = bytearray()
        for byte in data:
            queue = self.queues[self.position % 12]
            queue.append(byte)
            output.append(queue.popleft())
            self.position += 1
        return bytes(output)


class ConvolutionalEncoder:
    """Continuous K=7, G1=171oct, G2=133oct encoder."""

    def __init__(self):
        self.state = 0

    @staticmethod
    def _parity(value: int) -> int:
        return value.bit_count() & 1

    def process(self, bits: np.ndarray) -> np.ndarray:
        bits = np.asarray(bits, dtype=np.uint8)
        output = np.empty(2 * len(bits), dtype=np.uint8)
        for index, bit in enumerate(bits):
            register = (self.state << 1) | int(bit)
            output[2 * index] = self._parity(register & 0o171)
            output[2 * index + 1] = self._parity(register & 0o133)
            self.state = register & 0x3F
        return output


class DVBSEncoder:
    """Continuous DVB-S baseband encoder for already formed MPEG-TS packets."""

    def __init__(self, rate: str = "3/4", samples_per_symbol: int = 4):
        if rate not in PATTERNS:
            raise ValueError("unsupported DVB-S puncturing rate")
        self.rate = rate
        self.samples_per_symbol = samples_per_symbol
        self.interleaver = ConvolutionalInterleaver()
        self.convolutional = ConvolutionalEncoder()
        self.puncture_position = 0
        self.pending_bit = np.empty(0, dtype=np.uint8)
        self.filter_taps = rrc(beta=0.35, sps=self.samples_per_symbol)
        self.filter_state = np.zeros(len(self.filter_taps)-1, dtype=np.complex128)

    def encode_group(self, packets: bytes) -> dict[str, object]:
        randomized = energy_disperse(packets)
        outer = rs_encode(randomized)
        interleaved = self.interleaver.process(outer)
        bits = np.unpackbits(np.frombuffer(interleaved, np.uint8))
        mother = self.convolutional.process(bits)
        pattern = np.asarray(PATTERNS[self.rate], dtype=bool)
        keep = pattern[(self.puncture_position + np.arange(len(mother))) % len(pattern)]
        self.puncture_position = (self.puncture_position + len(mother)) % len(pattern)
        punctured = mother[keep]
        paired = np.r_[self.pending_bit, punctured]
        end = len(paired) // 2 * 2
        self.pending_bit = paired[end:].copy()
        symbols = mapping(paired[:end])
        impulses = np.zeros(len(symbols)*self.samples_per_symbol, dtype=np.complex128)
        impulses[::self.samples_per_symbol] = symbols
        samples, self.filter_state = lfilter(self.filter_taps, [1.], impulses, zi=self.filter_state)
        samples = samples.astype(np.complex64)
        return {
            "randomized": randomized,
            "outer_rs": outer,
            "interleaved": interleaved,
            "mother_bits": mother,
            "punctured_bits": punctured,
            "symbols": symbols,
            "samples": samples,
        }

    def flush_filter(self):
        """Drain pulse-shaping memory only; does not terminate a DVB-S trellis."""
        if len(self.pending_bit):
            raise ValueError("unpaired punctured bit: supply more TS packets before flushing")
        samples, self.filter_state = lfilter(self.filter_taps, [1.], np.zeros(len(self.filter_taps)-1), zi=self.filter_state)
        return samples.astype(np.complex64)

    def encode_stream(self, packets: bytes) -> list[dict[str, object]]:
        if len(packets) % 1504:
            raise ValueError("DVB-S stream must contain groups of eight TS packets")
        return [self.encode_group(packets[offset : offset + 1504]) for offset in range(0, len(packets), 1504)]
