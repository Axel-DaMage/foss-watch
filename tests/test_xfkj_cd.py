from datetime import datetime

import pytest

from tools.xfkj_cd import (
    GROUP_DEVICE_CONTROL_APP,
    GROUP_SETTING,
    KEY_IS_PAIR,
    XfkjCdPacket,
    dial_chunk_frame,
    dial_clock_info_request,
    dial_finish_frame,
    file_chunk_frame,
    file_finish_frame,
    file_start_frame,
    notification_push,
    pair,
    parse_status_code,
    phone_type_android,
    time_sync,
    timestamp_response,
)


def test_packet_round_trip_validates_lengths():
    packet = XfkjCdPacket(command=GROUP_SETTING, key=KEY_IS_PAIR, payload=b"\x02")
    encoded = packet.encode()
    assert encoded.hex() == "cd000612010a000102"
    assert XfkjCdPacket.decode(encoded) == packet


def test_decode_rejects_truncated_frame():
    with pytest.raises(ValueError, match="shorter"):
        XfkjCdPacket.decode(bytes.fromhex("cd000612"))


def test_decode_rejects_length_mismatch():
    with pytest.raises(ValueError, match="frame length mismatch"):
        XfkjCdPacket.decode(bytes.fromhex("cd000512010a000102"))


def test_pair_frame_matches_static_protocol_shape():
    assert pair().hex() == "cd000612010a000102"


def test_phone_type_frame():
    assert phone_type_android().hex() == "cd00061201ff000101"


def test_time_sync_bit_layout_for_fixed_datetime():
    # 2024-12-05 06:07:08 packs to 0x630a61c8 under the static layout.
    encoded = time_sync(datetime(2024, 12, 5, 6, 7, 8))
    assert encoded[:8].hex() == "cd00091201010004"
    assert encoded[8:].hex() == "630a61c8"
    assert XfkjCdPacket.decode(encoded).payload.hex() == "630a61c8"


def test_notification_push_prefixes_app_id_and_utf8_text():
    encoded = notification_push("hola", app_id=8)
    packet = XfkjCdPacket.decode(encoded)
    assert packet.command == GROUP_SETTING
    assert packet.key == 0x12
    assert packet.payload == b"\x08\x00\x00hola"


def test_timestamp_response_is_group_device_control_key_16():
    packet = XfkjCdPacket.decode(timestamp_response(epoch_seconds=1, tz_offset_seconds=-3600))
    assert packet.command == GROUP_DEVICE_CONTROL_APP
    assert packet.key == 0x10
    assert packet.payload.hex() == "00000001fffff1f0"


def test_dial_clock_info_request_is_readonly_control_frame():
    assert dial_clock_info_request().hex() == "cd00052001020000"


def test_dial_chunk_contains_sequence_data_and_additive_checksum():
    encoded = dial_chunk_frame(1, b"abc")
    packet = XfkjCdPacket.decode(encoded)
    assert packet.payload.hex() == "00016162630127"


def test_dial_finish_contains_file_length_and_sum32():
    packet = XfkjCdPacket.decode(dial_finish_frame(b"abc"))
    assert packet.payload.hex() == "0000000300000126"


def test_file_transfer_frames():
    start = XfkjCdPacket.decode(file_start_frame(b"abc"))
    assert (start.command, start.key, start.payload.hex()) == (0x22, 0x02, "0000000300000126")
    chunk = XfkjCdPacket.decode(file_chunk_frame(2, b"x"))
    assert (chunk.command, chunk.key, chunk.payload.hex()) == (0x22, 0x01, "000278007a")
    finish = XfkjCdPacket.decode(file_finish_frame())
    assert (finish.command, finish.key, finish.payload) == (0x22, 0x03, b"")


def test_parse_status_code_from_frame_payload():
    packet = XfkjCdPacket(command=0x20, key=0x01, payload=(1002).to_bytes(4, "big"))
    assert parse_status_code(packet.encode()) == 1002
