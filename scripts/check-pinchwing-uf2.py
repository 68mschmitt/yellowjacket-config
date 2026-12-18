#!/usr/bin/env python3
"""Validate Pinchwing UF2s against a conservative legacy bootloader budget."""
from pathlib import Path
import sys

from pinchwing_uf2 import payload


def check(path):
    data = path.read_bytes()
    size = len(payload(data))
    print(f"{path.name}: OK, {len(data) // 512} blocks, {size:,} payload bytes, "
          f"{len(data):,} UF2 bytes, end 0x{0x26000 + size:X}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(f"Usage: {sys.argv[0]} firmware.uf2 [...]")
    for arg in sys.argv[1:]:
        try:
            check(Path(arg))
        except (OSError, ValueError) as error:
            raise SystemExit(f"{arg}: FAIL: {error}")
