"""Watchface (dial) image conversion for algorithm-2 XFKJ devices.

Ported from the openwatch-LY736D project's WatchfaceConverter.kt, which was
reverse-engineered from the stock app's WatchThemeTools and validated against
reassembled real captures on the same LJ736 mainboard family our watch uses
(240x296, algorithm 2, LCD "P36").

Pipeline: RGB565 bottom-up rows -> rotatDerection byte transform -> 10-byte
proprietary header -> prepend the watch-model font binary.
"""

from __future__ import annotations

from dataclasses import dataclass

# Confirmed live on the LJ737(D) via dial-info query (group 0x20 key 0x02).
DEFAULT_WIDTH = 240
DEFAULT_HEIGHT = 296

# Matches Protocol.Dial.CHUNK_DATA_SIZE in the reference implementation.
CHUNK_DATA_SIZE = 202


def to_rgb565_bottom_up(pixel_rows: list[list[tuple[int, int, int]]]) -> bytes:
    """Convert rows of (r, g, b) pixels into bottom-up RGB565 little-endian bytes.

    Input is a height-list of width-lists in normal top-down order; the output
    is serialized bottom row first, matching a standard BMP layout.
    """
    out = bytearray()
    for row in reversed(pixel_rows):
        for r, g, b in row:
            rgb565 = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
            out += rgb565.to_bytes(2, "little")
    return bytes(out)


def rotat_derection(width: int, height: int, data: bytes) -> bytes:
    """Direct port of the stock app's rotatDerection(int, int, byte[]).

    Despite the name it is not a rotation: it reverses the whole buffer, then
    re-swaps byte pairs within each row. Kept byte-for-byte faithful because
    the exact transform is part of the wire format.
    """
    length = len(data)
    reversed_buf = data[::-1]
    out = bytearray(length)
    row_bytes = width * 2
    for row in range(height):
        for col in range(row_bytes):
            if col % 2 == 1:
                row_start = row * row_bytes
                row_end_idx = row_start + row_bytes - 1
                src_pos = row_end_idx - col
                byte_val = reversed_buf[src_pos]
                dst_pos = row_start + col
                out[dst_pos] = reversed_buf[src_pos + 1]
                out[dst_pos - 1] = byte_val
    return bytes(out)


def picture_header(width: int, height: int) -> bytes:
    """The 10-byte proprietary picture header: 1601 + w16LE + h16LE + 00000a00."""
    return (
        bytes([0x16, 0x01])
        + width.to_bytes(2, "little")
        + height.to_bytes(2, "little")
        + bytes([0x00, 0x00, 0x0A, 0x00])
    )


@dataclass(frozen=True, slots=True)
class DialFile:
    """A complete dial-transfer file: font binary + header + pixel payload."""

    data: bytes
    width: int
    height: int

    def chunks(self, chunk_size: int = CHUNK_DATA_SIZE) -> list[tuple[int, bytes]]:
        """Split into (sequence, bytes) pairs for the key-1 chunk frames."""
        return [
            (seq, self.data[offset : offset + chunk_size])
            for seq, offset in enumerate(range(0, len(self.data), chunk_size))
        ]

    def checksum32(self) -> int:
        """32-bit running byte sum matching the FINISH frame checksum."""
        return sum(self.data) & 0xFFFFFFFF


def build_dial_file(
    pixel_rows: list[list[tuple[int, int, int]]],
    font_blob: bytes,
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
) -> DialFile:
    """Assemble the complete dial file from image pixels and the font binary.

    pixel_rows must be exactly height rows of width pixels in top-down order.
    The font blob is a fixed per-model asset extracted from the stock app's
    cache — it is prepended verbatim before the picture header.
    """
    if len(pixel_rows) != height:
        raise ValueError(f"expected {height} rows, got {len(pixel_rows)}")
    for row in pixel_rows:
        if len(row) != width:
            raise ValueError(f"each row must have {width} pixels")
    if len(font_blob) < 100:
        raise ValueError(
            "font blob is a placeholder or missing: pull the real asset from "
            "the stock app's cache before building a dial file"
        )
    pixels = to_rgb565_bottom_up(pixel_rows)
    rotated = rotat_derection(width, height, pixels)
    data = bytes(font_blob) + picture_header(width, height) + rotated
    return DialFile(data=data, width=width, height=height)
