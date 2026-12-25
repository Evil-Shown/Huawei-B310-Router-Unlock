#!/usr/bin/env python3
"""Wrapper that monkeypatches balong.crc16_x25 with a table-driven version (identical results, ~50x faster)
and runs build_firmware.main() with the given command-line arguments."""
import sys, pathlib

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import balong  # noqa: E402

_TAB = []
for _i in range(256):
    _c = _i
    for _ in range(8):
        _c = (_c >> 1) ^ 0x8408 if _c & 1 else _c >> 1
    _TAB.append(_c)


def fast_crc16_x25(data: bytes) -> int:
    c = 0xFFFF
    for b in data:
        c = (c >> 8) ^ _TAB[(c ^ b) & 0xFF]
    return c ^ 0xFFFF


# sanity-check fast CRC against original on sample inputs
for _sample in (b"", b"a", b"123456789", bytes(range(256)) * 3):
    assert fast_crc16_x25(_sample) == balong.crc16_x25(_sample), "fast CRC mismatch!"

balong.crc16_x25 = fast_crc16_x25

import build_firmware  # noqa: E402

if __name__ == "__main__":
    build_firmware.main()
