"""Instrument one public-profile B burst, without transmitter/evaluator access.

This is a diagnostic companion to Carrier.recover, not a new receiver or a
new qualification campaign. Its decisions are checked against that receiver.
"""
import json
from pathlib import Path

import numpy as np
from numba import njit
from scipy.signal import fftconvolve, correlate

from modulation.qpsk import FS, rrc
from receiver.dsp import PRE, track
from receiver.streaming_iq import Carrier
from framing.burst import decode, N_BITS, DELAY, PACKETS
from fec.core import PATTERNS, depuncture, viterbi, interleave, RS


@njit(cache=True)
def tracking_trace(symbols, phase):
    out = np.empty_like(symbols)
    phases = np.empty(len(symbols)); frequencies = np.empty(len(symbols))
    errors = np.empty(len(symbols)); freq = 0.0
    for i in range(len(symbols)):
        z = symbols[i] * np.exp(-1j * phase); out[i] = z
        decision = (1 if z.real >= 0 else -1) + 1j * (1 if z.imag >= 0 else -1)
        error = np.angle(z * decision.conjugate())
        phases[i] = phase; frequencies[i] = freq; errors[i] = error
        freq += .00005 * error; phase += freq + .025 * error
    return out, freq, phases, frequencies, errors


def observe(x):
    n = 2 ** int(np.ceil(np.log2(len(x))))
    f = np.fft.fftfreq(n, 1 / FS); power = abs(np.fft.fft(x ** 4, n))
    allowed = np.flatnonzero(abs(f) < 400000)
    cfo = float(f[allowed[np.argmax(power[allowed])]] / 4)
    mf = fftconvolve(x * np.exp(-2j * np.pi * cfo * np.arange(len(x)) / FS), rrc())
    template = np.zeros((len(PRE) - 1) * 4 + 1, complex); template[::4] = PRE
    best = None; scores = []
    for frac in (0, .25, .5, .75):
        grid = np.arange(1024) + frac
        pilot = np.interp(grid, np.arange(len(mf)), mf.real) + 1j * np.interp(grid, np.arange(len(mf)), mf.imag)
        corr = correlate(pilot, template, mode='valid', method='direct')[:177]
        start = int(np.argmax(abs(corr))); score = float(abs(corr[start]))
        scores.append(abs(corr))
        if best is None or score > best[0]: best = (score, start, frac)
    _, start, frac = best
    count = int(np.resize(np.array(PATTERNS['3/4'], bool), 2 * N_BITS).sum())
    grid = start + frac + 4 * np.arange(len(PRE) + count // 2)
    before = np.interp(grid, np.arange(len(mf)), mf.real) + 1j * np.interp(grid, np.arange(len(mf)), mf.imag)
    phase = np.angle(np.sum(before[:len(PRE)] * PRE.conj()))
    tracked, slope, phases, frequencies, errors = tracking_trace(before, phase)
    production_tracked, production_slope = track(before, phase)
    assert np.array_equal(tracked, production_tracked) and slope == production_slope
    gain = np.mean((tracked[:len(PRE)] * PRE.conj()).real)
    symbols = tracked / gain
    metrics = np.column_stack((symbols[len(PRE):].real, symbols[len(PRE):].imag)).ravel()
    seq, payload, stat = decode(metrics)
    decoded = viterbi(depuncture(metrics, N_BITS, '3/4'))[:-6]
    received_rs = interleave(np.packbits(decoded).tobytes(), True)[DELAY:DELAY + PACKETS * 204]
    corrections = np.zeros((PACKETS, 204), np.uint8)
    corrected_rs = bytearray()
    for i in range(PACKETS):
        _, word, positions = RS.decode(received_rs[i * 204:(i + 1) * 204])
        corrected_rs.extend(word); corrections[i, np.array(positions, int)] = 1
    prod_seq, prod_payload, prod_stat = Carrier().recover(x)
    assert seq == prod_seq and payload == prod_payload
    assert int(corrections.sum()) == stat['rs_corrections'] == prod_stat['rs_corrections']
    arrays = dict(matched=mf, symbol_before=before, symbols=symbols, metrics=metrics,
                  phase=phases, frequency=frequencies, phase_error=errors,
                  pilot_scores=np.asarray(scores), decoded_bits=decoded,
                  received_rs=np.frombuffer(received_rs, np.uint8),
                  corrected_rs=np.frombuffer(bytes(corrected_rs), np.uint8),
                  rs_correction_map=corrections)
    stats = dict(prod_stat, coarse_cfo_hz=cfo, pilot_gain=float(gain), sequence=seq,
                 payload_bytes=len(payload), production_decisions_identical=True,
                 scope='One preserved R3 IQ burst; receiver public profile only; no truth mounted')
    return arrays, payload, stats


if __name__ == '__main__':
    output = Path('/output'); output.mkdir(exist_ok=True)
    x = np.fromfile('/inbox/capture.sigmf-data', dtype='<c8')
    arrays, payload, stats = observe(x)
    np.savez_compressed(output / 'trace.npz', **arrays)
    (output / 'payload.bin').write_bytes(payload)
    (output / 'trace.json').write_text(json.dumps(stats, indent=2))
