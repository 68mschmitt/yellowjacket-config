"""Shared checks for Pinchwing application images, including the legacy bootloader limit."""
import struct


def payload(data):
    if not data or len(data) % 512:
        raise ValueError("not a complete UF2 file")
    count = len(data) // 512
    # Avoid both old block-count limits and old application flash boundaries.
    # This is deliberately stricter than Zephyr's 792 KB linker region.
    if count >= 2048:
        raise ValueError(
            f"{count} blocks / {count * 256:,} payload bytes exceeds legacy budget "
            "(fewer than 2048 blocks / 512 KiB required)"
        )
    result = bytearray()
    for index in range(count):
        block = data[index * 512:(index + 1) * 512]
        magic0, magic1, flags, address, size, number, total, family = struct.unpack_from("<8I", block)
        if (magic0, magic1, struct.unpack_from("<I", block, 508)[0]) != (
            0x0A324655, 0x9E5D5157, 0x0AB16F30
        ):
            raise ValueError(f"invalid UF2 magic in block {index}")
        if flags != 0x2000 or family != 0xADA52840 or size != 256:
            raise ValueError(f"unexpected nRF52840 block format at {index}")
        if number != index or total != count:
            raise ValueError(f"incomplete/out-of-order block set at {index}")
        if address != 0x26000 + index * 256:
            raise ValueError("unexpected application address range")
        result.extend(block[32:32 + size])
    return bytes(result)
