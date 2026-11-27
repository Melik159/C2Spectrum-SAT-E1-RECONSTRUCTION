"""G.704 CRC-4 framing and bounded G.706 monitoring for 2048 kbit/s E1."""
from __future__ import annotations

import numpy as np

FAS = 0x1B
NFAS = 0x5F
MFAS_BITS = (0, 0, 1, 0, 1, 1)


def _make_crc4_table() -> np.ndarray:
    table = np.empty((16, 256), dtype=np.uint8)
    for initial in range(16):
        for byte in range(256):
            remainder = initial
            for shift in range(7, -1, -1):
                top = (remainder >> 3) & 1
                remainder = ((remainder << 1) & 0xF) | ((byte >> shift) & 1)
                if top:
                    remainder ^= 0x3
            table[initial, byte] = remainder
    return table


_CRC4_TABLE = _make_crc4_table()


def crc4_blocks(frames: np.ndarray) -> np.ndarray:
    """Vectorized CRC words for a whole number of eight-frame SMFs."""
    values = np.asarray(frames, dtype=np.uint8)
    if values.ndim != 2 or values.shape[1] != 32 or len(values) % 8:
        raise ValueError("CRC-4 blocks require n*8 E1 frames")
    octets = values.reshape(-1, 256).copy()
    octets[:, (0, 64, 128, 192)] &= 0x7F
    remainder = np.zeros(len(octets), dtype=np.uint8)
    for column in range(256):
        remainder = _CRC4_TABLE[remainder, octets[:, column]]
    for _ in range(4):
        top = remainder >> 3
        remainder = ((remainder << 1) & 0xF) ^ (top * 0x3)
    return remainder


def received_crc_blocks(frames: np.ndarray) -> np.ndarray:
    values = np.asarray(frames, dtype=np.uint8)
    if values.ndim != 2 or values.shape[1] != 32 or len(values) % 8:
        raise ValueError("received CRC words require n*8 E1 frames")
    bits = (values.reshape(-1, 8, 32)[:, (0, 2, 4, 6), 0] >> 7) & 1
    return (bits[:, 0] << 3) | (bits[:, 1] << 2) | (bits[:, 2] << 1) | bits[:, 3]


def crc4_smf(frames: np.ndarray) -> int:
    """Return C1..C4 for one eight-frame (2048-bit) sub-multiframe."""
    block = np.asarray(frames, dtype=np.uint8)
    if block.shape != (8, 32):
        raise ValueError("CRC-4 SMF must contain 8 E1 frames")
    return int(crc4_blocks(block)[0])


def _set_crc_word(frames: np.ndarray, word: int) -> None:
    for index, frame in enumerate((0, 2, 4, 6)):
        bit = (word >> (3 - index)) & 1
        frames[frame, 0] = (frames[frame, 0] & 0x7F) | (bit << 7)


def apply_crc4(frames: np.ndarray, previous_crc: int = 0, aligned: bool = True) -> tuple[np.ndarray, int]:
    """Apply Table 5B framing; CRC in SMF N protects SMF N-1.

    The caller carries the returned remainder to the next streaming chunk.  The
    first SMF therefore contains ``previous_crc`` and is not self-validating.
    """
    output = np.asarray(frames, dtype=np.uint8).copy()
    if output.ndim != 2 or output.shape[1] != 32 or len(output) % 16:
        raise ValueError("CRC-4 encoding requires a whole number of 16-frame multiframes")
    pending = previous_crc & 0xF
    for multiframe in range(0, len(output), 16):
        for local in range(16):
            if local % 2 == 0:
                output[multiframe + local, 0] = FAS
            else:
                bit1 = MFAS_BITS[(local - 1) // 2] if local <= 11 else int(aligned)
                output[multiframe + local, 0] = NFAS | (bit1 << 7)
    remainders = crc4_blocks(output)
    transmitted = np.r_[np.uint8(pending), remainders[:-1]]
    blocks = output.reshape(-1, 8, 32)
    for bit_index, frame in enumerate((0, 2, 4, 6)):
        blocks[:, frame, 0] = (blocks[:, frame, 0] & 0x7F) | (((transmitted >> (3 - bit_index)) & 1) << 7)
    pending = int(remainders[-1])
    return output, pending


def received_crc(frames: np.ndarray) -> int:
    return int(received_crc_blocks(frames)[0])


def find_frame_alignment(data: bytes) -> tuple[np.ndarray, int]:
    raw = np.frombuffer(data, np.uint8)
    for offset in range(min(32, max(0, len(raw) - 96))):
        usable = (len(raw) - offset) // 32 * 32
        frames = raw[offset : offset + usable].reshape(-1, 32)
        for parity in (0, 1):
            if len(frames) - parity < 3:
                continue
            first, second, third = frames[parity : parity + 3, 0]
            if (first & 0x7F) == FAS and second & 0x40 and (third & 0x7F) == FAS:
                return frames[parity:], offset + parity * 32
    raise ValueError("G.706 frame alignment not recovered")


def monitor(frames: np.ndarray) -> dict[str, object]:
    frames = np.asarray(frames, dtype=np.uint8)
    if frames.ndim != 2 or frames.shape[1] != 32:
        raise ValueError("E1 frames must have shape (n, 32)")
    fas_ok = (frames[0::2, 0] & 0x7F) == FAS
    nfas_ok = (frames[1::2, 0] & 0x40) != 0

    def runs_of_three_bad(values: np.ndarray) -> int:
        run = events = 0
        for good in values:
            run = 0 if good else run + 1
            if run == 3:
                events += 1
        return events

    mfas_positions = []
    for start in range(0, len(frames) - 15, 16):
        bits = tuple(int((frames[start + local, 0] >> 7) & 1) for local in (1, 3, 5, 7, 9, 11))
        if bits == MFAS_BITS:
            mfas_positions.append(start)
    crc_errors = 0
    crc_checks = 0
    for start in range(0, len(frames) - 15, 8):
        current = frames[start : start + 8]
        following = frames[start + 8 : start + 16]
        crc_checks += 1
        crc_errors += crc4_smf(current) != received_crc(following)
    all_ones = bool(frames.size and np.all(frames == 0xFF))
    return {
        "frames": len(frames),
        "fas_errors": int((~fas_ok).sum()),
        "nfas_bit2_errors": int((~nfas_ok).sum()),
        "loss_of_alignment_events": runs_of_three_bad(fas_ok) + runs_of_three_bad(nfas_ok),
        "mfas_positions": mfas_positions,
        "crc_multiframe_aligned": len(mfas_positions) >= 2 and any(b - a <= 64 for a, b in zip(mfas_positions, mfas_positions[1:])),
        "crc_checks": crc_checks,
        "crc_errors": int(crc_errors),
        "rai_frames": int(((frames[1::2, 0] & 0x20) != 0).sum()),
        "ais": all_ones,
    }
