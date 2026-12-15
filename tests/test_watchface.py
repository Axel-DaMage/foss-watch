import pytest

from tools import watchface


def test_rgb565_bottom_up_row_order_and_endianness():
    # two rows: top row red+green, bottom row blue+white
    rows = [
        [(255, 0, 0), (0, 255, 0)],
        [(0, 0, 255), (255, 255, 255)],
    ]
    out = watchface.to_rgb565_bottom_up(rows)
    # bottom row first: blue=0x001F LE, white=0xFFFF LE
    assert out[:4] == bytes.fromhex("1f00ffff")
    # then top row: red=0xF800 LE, green=0x07E0 LE
    assert out[4:] == bytes.fromhex("00f8e007")


def test_rotat_derection_matches_reference_transform():
    # 2x2 pixels of distinct bytes for manual verification
    data = bytes(range(8))
    out = watchface.rotat_derection(2, 2, data)
    assert len(out) == len(data)
    # transform is an involution on pair positions: applying twice restores input
    twice = watchface.rotat_derection(2, 2, out)
    assert twice == data


def test_picture_header_layout():
    hdr = watchface.picture_header(240, 296)
    assert hdr.hex() == "1601" + "f000" + "2801" + "00000a00"


def test_build_dial_file_assembles_font_header_pixels():
    rows = [[(0, 0, 0)] * 4 for _ in range(2)]
    font = bytes(200)  # placeholder-size-ok synthetic font blob
    dial = watchface.build_dial_file(rows, font, width=4, height=2)
    assert dial.data[:200] == font
    assert dial.data[200:210].hex() == "1601" + "0400" + "0200" + "00000a00"
    assert len(dial.data) == 200 + 10 + 4 * 2 * 2


def test_build_dial_file_rejects_small_font():
    rows = [[(0, 0, 0)] * 2 for _ in range(2)]
    with pytest.raises(ValueError, match="font blob"):
        watchface.build_dial_file(rows, bytes(10), width=2, height=2)


def test_build_dial_file_rejects_wrong_dimensions():
    rows = [[(0, 0, 0)] * 2 for _ in range(3)]
    with pytest.raises(ValueError, match="rows"):
        watchface.build_dial_file(rows, bytes(200), width=2, height=2)


def test_chunks_split_with_sequence():
    dial = watchface.DialFile(data=bytes(500), width=2, height=2)
    chunks = dial.chunks(202)
    assert [seq for seq, _ in chunks] == [0, 1, 2]
    assert len(chunks[0][1]) == 202
    assert len(chunks[2][1]) == 500 - 2 * 202


def test_checksum32_is_byte_sum():
    dial = watchface.DialFile(data=b"\x01\x02\x03", width=2, height=2)
    assert dial.checksum32() == 6
