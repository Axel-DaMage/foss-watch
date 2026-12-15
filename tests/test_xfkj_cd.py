from datetime import datetime

import pytest

from tools import xfkj_cd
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


def test_dial_chunk_is_sequence_plus_raw_data_no_checksum():
    # capture-validated: chunk payloads carry no per-chunk checksum
    encoded = dial_chunk_frame(1, b"abc")
    packet = XfkjCdPacket.decode(encoded)
    assert packet.payload.hex() == "0001616263"


def test_dial_start_frame_matches_capture():
    # custom photo source type 0x04, fixed 5-byte payload
    assert xfkj_cd.dial_start_frame(0x04).hex() == "cd000a1f010200050400ffffff"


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


class TestDcAckDecode:
    def test_decode_live_pair_ack(self):
        # captured live on LJ737(D) 2026-12-14: ACK for pair()
        ack = xfkj_cd.XfkjDcAck.decode(bytes.fromhex("dc0005120a000901"))
        assert ack.command == 0x12
        assert ack.key == 0x0A
        assert ack.echo_length == 9  # total length of the pair() request frame
        assert ack.status == 1

    def test_decode_rejects_cd_frame(self):
        with pytest.raises(ValueError):
            xfkj_cd.XfkjDcAck.decode(bytes.fromhex("cd000612010a000102"))

    def test_echo_length_matches_request_size(self):
        # pair() is 9 bytes total; echo_length was 9 in the live capture
        assert len(xfkj_cd.pair()) == 9


class TestReassembler:
    def test_two_fragment_dial_info(self):
        # live capture: dial-info response split across two notifications
        r = xfkj_cd.Reassembler()
        assert r.feed(bytes.fromhex("cd001e2001020019000000f0012803503336054c")) is None
        frame = r.feed(bytes.fromhex("4a3733360002fffe0100000000"))
        assert frame is not None
        pkt = xfkj_cd.XfkjCdPacket.decode(frame)
        assert pkt.command == 0x20
        assert pkt.key == 0x02
        assert int.from_bytes(pkt.payload[2:4], "big") == 240
        assert int.from_bytes(pkt.payload[4:6], "big") == 296

    def test_single_notification_frame_passes_through(self):
        r = xfkj_cd.Reassembler()
        frame = r.feed(bytes.fromhex("cd000b1a010a0006f8f2cee616a8"))
        assert frame is not None
        pkt = xfkj_cd.XfkjCdPacket.decode(frame)
        assert pkt.command == 0x1A
        assert pkt.key == 0x0A

    def test_decode_any_routes_ack(self):
        result = xfkj_cd.decode_any(bytes.fromhex("dc0005120a000901"))
        assert isinstance(result, xfkj_cd.XfkjDcAck)


class TestScheduleHelpers:
    """Payload layouts cross-validated against Gadgetbridge FitProDeviceSupport."""

    def test_dnd_schedule_layout(self):
        pkt = XfkjCdPacket.decode(xfkj_cd.dnd_schedule(True, 22 * 60, 6 * 60))
        assert (pkt.command, pkt.key) == (GROUP_SETTING, 0x14)
        assert pkt.payload == bytes([1, 0x05, 0x28, 0x01, 0x68])  # 1320, 360

    def test_dnd_off_zeroes_window(self):
        pkt = XfkjCdPacket.decode(xfkj_cd.dnd_schedule(False))
        assert pkt.payload == bytes(5)

    def test_sleep_times_and_lift_share_layout(self):
        s = XfkjCdPacket.decode(xfkj_cd.sleep_times(True, 60, 120))
        lift = XfkjCdPacket.decode(xfkj_cd.display_on_lift(True, 60, 120))
        assert s.key == 0x0F and lift.key == 0x09
        assert s.payload == lift.payload == bytes([1, 0, 60, 0, 120])

    def test_schedule_rejects_out_of_range(self):
        with pytest.raises(ValueError):
            xfkj_cd.dnd_schedule(True, 24 * 60, 0)


class TestUserData:
    def test_bitfield_packing(self):
        # male, age 30, 175cm, 70kg, metric -> 0x9EAF8CA1
        pkt = XfkjCdPacket.decode(xfkj_cd.user_data(male=True, age=30, height_cm=175, weight_kg=70))
        assert pkt.key == 0x04
        packed = int.from_bytes(pkt.payload, "big")
        assert packed >> 31 == 1
        assert (packed >> 24) & 0x7F == 30
        assert (packed >> 15) & 0x1FF == 175
        assert (packed >> 5) & 0x3FF == 70
        assert packed & 0x1F == 1

    def test_female_imperial(self):
        pkt = XfkjCdPacket.decode(
            xfkj_cd.user_data(male=False, age=25, height_cm=160, weight_kg=55, imperial=True)
        )
        packed = int.from_bytes(pkt.payload, "big")
        assert packed >> 31 == 0
        assert packed & 0x1F == 2


class TestAlarm:
    def test_five_byte_entry(self):
        pkt = XfkjCdPacket.decode(xfkj_cd.alarm(datetime(2026, 12, 15, 7, 30), repetition=0x3E, slot=2))
        assert pkt.key == 0x02
        assert len(pkt.payload) == 5
        packed = int.from_bytes(pkt.payload, "big")
        assert (packed >> 14) & 0x3F == 30
        assert (packed >> 20) & 0x1F == 7
        assert (packed >> 25) & 0x1F == 15
        assert (packed >> 30) & 0x0F == 12
        assert (packed >> 34) & 0x3F == 26
        assert (packed >> 11) & 0x7 == 2  # slot index occupies bits11-13
        assert packed & 0x7F == 0x3E  # weekday mask in bits0-6


class TestOtherHelpers:
    def test_weather_payload(self):
        pkt = XfkjCdPacket.decode(xfkj_cd.weather(12, 21, 3))
        assert (pkt.key, pkt.payload) == (0x20, bytes([12, 21, 3, 0]))

    def test_auto_heart_rate_payload(self):
        pkt = XfkjCdPacket.decode(xfkj_cd.auto_heart_rate(True, False, 60, 6 * 60, 23 * 60))
        assert pkt.key == 0x16
        assert pkt.payload.hex() == "0100003c01680564"

    def test_long_sit_on_and_off(self):
        on = XfkjCdPacket.decode(xfkj_cd.long_sit_reminder(True, 4, 8, 16))
        assert on.payload.hex() == "000100960408107f"
        off = XfkjCdPacket.decode(xfkj_cd.long_sit_reminder(False))
        assert off.payload.hex() == "000000960408167f"

    def test_vibrations(self):
        assert XfkjCdPacket.decode(xfkj_cd.device_vibrations(True)).payload == bytes([1] * 4)
        assert XfkjCdPacket.decode(xfkj_cd.device_vibrations(False)).payload == bytes(4)

    def test_wear_location(self):
        assert XfkjCdPacket.decode(xfkj_cd.wear_location(False)).payload == b"\x00"
        assert XfkjCdPacket.decode(xfkj_cd.wear_location(True)).payload == b"\x01"


class TestResponseParsers:
    def test_schedule_state_decode_live_capture(self):
        # live: 1A/09 DND response payload 00 0528 01e0 -> off, 22:00-08:00
        s = xfkj_cd.ScheduleState.decode(bytes.fromhex("00052801e0"))
        assert not s.enabled
        assert s.start_minutes == 22 * 60
        assert s.end_minutes == 8 * 60
        assert s.window_hhmm() == "22:00-08:00"

    def test_schedule_state_rejects_wrong_length(self):
        with pytest.raises(ValueError):
            xfkj_cd.ScheduleState.decode(b"\x00" * 4)

    def test_parse_dial_info_live_capture(self):
        # live LJ737(D) dial-info response payload
        payload = bytes.fromhex("000000f0012803503336054c4a3733360002fffe0100000000")
        info = xfkj_cd.parse_dial_info(payload)
        assert info["width"] == 240
        assert info["height"] == 296
        assert info["strings"] == ["P36", "LJ736"]


class TestActivityParsers:
    def test_decode_packed_date(self):
        # 2026-12-15: year-off 26 << 9 | 12 << 5 | 15 = 0x359 + ... compute directly
        value = (26 << 9) | (12 << 5) | 15
        assert xfkj_cd.decode_packed_date(value.to_bytes(2, "big")) == (2026, 12, 15)

    def test_step_data_roundtrip_bit_layout(self):
        # build one 8-byte record: steps=500, calories=30, kind=1, dur=3, dist=400, t=40
        data = (
            (500 << 52)
            | (3 << 48)
            | (400 << 32)
            | (40 << 21)
            | (1 << 19)
            | 30
        )
        date = ((26 << 9) | (12 << 5) | 15).to_bytes(2, "big")
        payload = bytes(8) + date + b"\x00\x00" + data.to_bytes(8, "big")
        result = xfkj_cd.parse_step_data_payload(payload)
        assert result["date"] == (2026, 12, 15)
        assert len(result["samples"]) == 1
        s = result["samples"][0]
        assert s.steps == 500
        assert s.calories == 30
        assert s.activity_kind == 1
        assert s.duration_units == 3
        assert s.distance == 400
        assert s.encoded_time == 40
        # 40 x 15min = 600min = 10h -> 36000s
        assert s.seconds_of_day == 36000

    def test_sleep_data_bit_layout(self):
        # one 4-byte record: encoded_time(min)=720 (noon), kind=5
        data = (720 << 16) | 5
        date = ((26 << 9) | (1 << 5) | 2).to_bytes(2, "big")
        payload = bytes(8) + date + b"\x00\x00" + data.to_bytes(4, "big")
        result = xfkj_cd.parse_sleep_data_payload(payload)
        assert result["date"] == (2026, 1, 2)
        s = result["samples"][0]
        assert s.encoded_time == 720
        assert s.activity_kind == 5
        assert s.seconds_of_day == 43200

    def test_day_totals_parse(self):
        payload = (
            bytes(10)
            + (12345).to_bytes(4, "big")
            + (6789).to_bytes(4, "big")
            + (321).to_bytes(2, "big")
        )
        totals = xfkj_cd.parse_day_totals_payload(payload)
        assert totals == {"steps": 12345, "distance": 6789, "calories": 321}

    def test_day_totals_rejects_short(self):
        with pytest.raises(ValueError):
            xfkj_cd.parse_day_totals_payload(bytes(12))


class TestPushSwitches:
    def test_parse_11_slots(self):
        payload = bytes([1, 1, 0, 0, 1, 1, 0, 0, 1, 0, 0])
        states = xfkj_cd.parse_push_switches(payload)
        assert states["call"] is True
        assert states["wechat"] is False
        assert states["whatsapp"] is True
        assert "messenger" not in states
        assert len(states) == 11

    def test_parse_20_slots(self):
        payload = bytes([0x01] * 19 + [0x00])
        states = xfkj_cd.parse_push_switches(payload)
        assert len(states) == 20
        assert states["call"] is True
        assert states["messenger"] is False

    def test_parse_ignores_non_binary_values(self):
        states = xfkj_cd.parse_push_switches(bytes([0x13, 0x01]))
        assert states["call"] is False
        assert states["sms"] is True

    def test_write_default_11(self):
        frame = xfkj_cd.enable_all_push_categories()
        pkt = xfkj_cd.XfkjCdPacket.decode(frame)
        assert pkt.command == xfkj_cd.GROUP_SETTING
        assert pkt.key == 0x07
        assert pkt.payload == bytes([1] * 11)

    def test_write_custom_states(self):
        states = bytes([1] * 20)
        pkt = xfkj_cd.XfkjCdPacket.decode(xfkj_cd.enable_push_categories(states))
        assert pkt.payload == states

    def test_call_state_push_two_byte_prefix(self):
        pkt = xfkj_cd.XfkjCdPacket.decode(xfkj_cd.call_state_push(1, "Axel"))
        assert pkt.key == 0x11
        assert pkt.payload == bytes([1, 0]) + b"Axel"

    def test_call_end_push(self):
        pkt = xfkj_cd.XfkjCdPacket.decode(xfkj_cd.call_end_push())
        assert pkt.key == 0x11
        assert pkt.payload == b"\x00\x00"

    def test_build_ack_for_received_frame(self):
        # a 9-byte 0xCD frame (e.g. 1-byte payload response)
        frame = xfkj_cd.encode_command(0x1A, 0x07, b"\x00")
        ack = xfkj_cd.build_ack_for(frame)
        assert ack == bytes([0xDC, 0x00, 0x05, 0x1A, 0x01, 0x00, 0x09, 0x01])

    def test_build_ack_rejects_non_cd(self):
        with pytest.raises(ValueError):
            xfkj_cd.build_ack_for(b"\xdc\x00\x05\x12\x0a\x00\x09\x01")

    def test_parse_hr_history(self):
        # date packed 2025-12-14 at bytes 8-9, byte 10 pad, count at 11
        date_packed = ((2025 - 2000) << 9) | (12 << 5) | 14
        payload = bytes(8) + date_packed.to_bytes(2, "big") + b"\x00\x02"
        payload += (3600).to_bytes(4, "big") + bytes([72])   # 01:00, hr 72
        payload += (7200).to_bytes(4, "big") + bytes([80])   # 02:00, hr 80
        result = xfkj_cd.parse_hr_history_payload(payload)
        assert result["date"] == (2025, 12, 14)
        assert result["samples"][0] == {"seconds_of_day": 3600, "heart_rate": 72}
        assert result["samples"][1]["heart_rate"] == 80
