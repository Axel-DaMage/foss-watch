"""Clean-room helpers for the XFKJ/FitPro-style 0xCD BLE packet family.

The constants in this module are factual interoperability data recovered by static
analysis of companion-app behavior. They are hypotheses for a given physical watch
until confirmed by a live capture or device experiment.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

HEAD = 0xCD
ACK_HEAD = 0xDC
VERSION = 0x01

# Main GATT shape used by the Doufit/FitPro-family implementation.
SERVICE_MAIN = "6e401301-b5a3-f393-e0a9-e50e24dcca9d"
CHAR_WRITE = "6e400002-b5a3-f393-e0a9-e50e24dcca9d"
CHAR_NOTIFY = "6e400003-b5a3-f393-e0a9-e50e24dcca9d"
CHAR_ALIPAY_WRITE = "6e400005-b5a3-f393-e0a9-e50e24dcca9d"

# Standard services used by the same companion implementation.
SERVICE_DEVICE_INFORMATION = "0000180a-0000-1000-8000-00805f9b34fb"
CHAR_FIRMWARE_REVISION = "00002a26-0000-1000-8000-00805f9b34fb"
CHAR_HARDWARE_REVISION = "00002a27-0000-1000-8000-00805f9b34fb"
CHAR_SOFTWARE_REVISION = "00002a28-0000-1000-8000-00805f9b34fb"
SERVICE_BATTERY = "0000180f-0000-1000-8000-00805f9b34fb"
CHAR_BATTERY_LEVEL = "00002a19-0000-1000-8000-00805f9b34fb"

# Command groups (byte 3 in normal frames).
GROUP_FIRMWARE_UPGRADE = 0x11
GROUP_SETTING = 0x12
GROUP_BINDING = 0x13
GROUP_STRAPPED_EQUIPMENT = 0x14
GROUP_SPORT = 0x15
GROUP_RESET_DEVICE = 0x16
GROUP_MSG_PUSH_SWITCH = 0x17
GROUP_ALARM_LISTS = 0x18
GROUP_OTHER_SET_INFO = 0x19
GROUP_SET_INFO_BY_KEY = 0x1A
GROUP_TEST_MODE = 0x1B
GROUP_DEVICE_CONTROL_APP = 0x1C
GROUP_DEVICE_RESET = 0x1D
GROUP_DIAL_UPDATE = 0x1F
GROUP_DIAL_READ = 0x20
GROUP_FILE_SEND = 0x22
GROUP_FILE_STATUS = 0x23
GROUP_VOICE_CHAT = 0x24

# Setting keys used by common benign/diagnostic commands.
KEY_PHONE_TYPE = 0xFF
KEY_HEART_RATE = 0xFE
KEY_SYNC_TIME = 0x01
KEY_IS_PAIR = 0x0A
KEY_LANGUAGE = 0x15
KEY_ENTER_OTA_MODE = 0x19
KEY_NOTIFY_MESSAGE_PUSH = 0x12
KEY_PHONE_CALL_PUSH = 0x11
KEY_TIMESTAMP_RESPONSE = 0x10

# Device-control keys observed in static analysis. These are normally sent by the
# watch to the phone, but they are important when emulating either side.
DEVICE_KEY_FIND_PHONE = 0x01
DEVICE_KEY_TAKE_PHOTO = 0x02
DEVICE_KEY_OPEN_CAMERA = 0x03
DEVICE_KEY_EXIT_CAMERA = 0x04
DEVICE_KEY_EXIT_HEART = 0x05
DEVICE_KEY_EXIT_BLOOD = 0x06
DEVICE_KEY_HANG_UP = 0x07
DEVICE_KEY_EXIT_MEASURE = 0x08
DEVICE_KEY_ANSWER_PHONE = 0x09
DEVICE_KEY_MUSIC_PREVIOUS = 0x0A
DEVICE_KEY_MUSIC_PLAY_PAUSE = 0x0B
DEVICE_KEY_MUSIC_NEXT = 0x0C
DEVICE_KEY_EXIT_SPO2 = 0x0D
DEVICE_KEY_STOP_FIND_PHONE = 0x0E
DEVICE_KEY_QUERY_RECENT_SLEEP = 0x0F
DEVICE_KEY_GET_TIMESTAMP = 0x10
DEVICE_KEY_GET_ALIPAY_PASS_THROUGH = 0x11
DEVICE_KEY_REQUEST_DISCONNECT_BLE = 0x12


@dataclass(frozen=True, slots=True)
class XfkjCdPacket:
    """One normal 0xCD command frame."""

    command: int
    key: int
    payload: bytes = b""

    def encode(self) -> bytes:
        """Encode as CD len16 command 01 key payload_len16 payload."""
        for field_name, value in (("command", self.command), ("key", self.key)):
            if not 0 <= value <= 0xFF:
                raise ValueError(f"{field_name} must fit in one byte")
        if len(self.payload) > 0xFFFF:
            raise ValueError("payload is too large for the two-byte length field")
        length_after_header = 5 + len(self.payload)
        return (
            bytes(
                [
                    HEAD,
                    (length_after_header >> 8) & 0xFF,
                    length_after_header & 0xFF,
                    self.command,
                    VERSION,
                    self.key,
                    (len(self.payload) >> 8) & 0xFF,
                    len(self.payload) & 0xFF,
                ]
            )
            + self.payload
        )

    @classmethod
    def decode(cls, frame: bytes) -> XfkjCdPacket:
        """Decode one complete normal frame and validate all length fields."""
        if len(frame) < 8:
            raise ValueError("frame is shorter than the fixed 8-byte header")
        if frame[0] != HEAD:
            raise ValueError(f"expected 0x{HEAD:02x} frame head, got 0x{frame[0]:02x}")
        declared_after_header = int.from_bytes(frame[1:3], "big")
        if declared_after_header != len(frame) - 3:
            raise ValueError(
                "frame length mismatch: "
                f"header declares {declared_after_header}, actual is {len(frame) - 3}"
            )
        if frame[4] != VERSION:
            raise ValueError(f"unsupported protocol version byte 0x{frame[4]:02x}")
        payload_length = int.from_bytes(frame[6:8], "big")
        if payload_length != len(frame) - 8:
            raise ValueError(
                "payload length mismatch: "
                f"header declares {payload_length}, actual is {len(frame) - 8}"
            )
        return cls(command=frame[3], key=frame[5], payload=frame[8:])


@dataclass
class XfkjDcAck:
    """One 0xDC acknowledge frame as observed live on the LJ737(D).

    Live captures show the shape: DC len16BE command key echo_len status
    where len16BE counts the bytes after itself (always 5 in practice),
    echo_len equals the total byte length of the request frame being
    acknowledged, and status 0x01 accompanies accepted commands.
    """

    command: int
    key: int
    echo_length: int
    status: int

    @classmethod
    def decode(cls, frame: bytes) -> XfkjDcAck:
        if len(frame) != 8:
            raise ValueError(f"ack frames observed so far are 8 bytes, got {len(frame)}")
        if frame[0] != ACK_HEAD:
            raise ValueError(f"expected 0x{ACK_HEAD:02x} ack head, got 0x{frame[0]:02x}")
        declared = int.from_bytes(frame[1:3], "big")
        if declared != len(frame) - 3:
            raise ValueError(f"ack length mismatch: declares {declared}, actual {len(frame) - 3}")
        if frame[3 + 2] != 0x00:
            raise ValueError(f"unexpected ack separator byte 0x{frame[5]:02x}")
        return cls(
            command=frame[3],
            key=frame[4],
            echo_length=frame[6],
            status=frame[7],
        )


class Reassembler:
    """Glue for watch→phone frames split across 20-byte BLE notifications.

    Feed every notification payload; returns a complete frame bytes object
    when the declared length is satisfied. Handles both 0xCD data frames and
    ignores unrelated short notifications like 0xDC acks (which fit in one).
    """

    def __init__(self) -> None:
        self._buf = bytearray()

    def feed(self, data: bytes) -> bytes | None:
        if not data:
            return None
        if data[0] in (HEAD, ACK_HEAD) and not self._buf:
            self._buf = bytearray(data)
        elif self._buf:
            self._buf += data
        else:
            return None
        if len(self._buf) < 3:
            return None
        declared = int.from_bytes(self._buf[1:3], "big") + 3
        if len(self._buf) >= declared:
            frame = bytes(self._buf[:declared])
            rest = self._buf[declared:]
            self._buf = bytearray(rest)
            return frame
        return None

    def reset(self) -> None:
        self._buf = bytearray()


def decode_any(frame: bytes):
    """Decode a complete frame as either a 0xCD packet or a 0xDC ack."""
    if frame and frame[0] == ACK_HEAD:
        return XfkjDcAck.decode(frame)
    return XfkjCdPacket.decode(frame)


def build_ack_for(received_frame: bytes) -> bytes:
    """Build the phone-side 0xDC ack for a watch-initiated 0xCD data frame.

    Vendor SendData.getReturnAck emits `DC 00 05 <group> 01 <len u16BE> 01`
    where len = plen+3 = the total length of the received frame. The watch
    waits for this ack before continuing multi-packet transfers (history
    sync, sports data) — the companion MUST reply with it or sync stalls.
    """
    if not received_frame or received_frame[0] != HEAD:
        raise ValueError("can only ack received 0xCD data frames")
    return (
        bytes([ACK_HEAD, 0x00, 0x05, received_frame[3], 0x01])
        + len(received_frame).to_bytes(2, "big")
        + b"\x01"
    )


def encode_command(command: int, key: int, payload: bytes = b"") -> bytes:
    return XfkjCdPacket(command=command, key=key, payload=payload).encode()


def encode_single_byte(command: int, key: int, value: int) -> bytes:
    if not 0 <= value <= 0xFF:
        raise ValueError("value must fit in one byte")
    return encode_command(command, key, bytes([value]))


def pair() -> bytes:
    """Benign-looking initial pairing-state command used by the stock implementation."""
    return encode_single_byte(GROUP_SETTING, KEY_IS_PAIR, 0x02)


def bind() -> bytes:
    """Short-form first-time bind frame, sent only once after the initial pair.

    Cross-validated against the openwatch-LY736D project (same LJ736 mainboard
    family): resends soft-reset the watch UI to defaults, so only use it when
    a first-time bind is intended.
    """
    return bytes([HEAD, 0x00, 0x02, GROUP_BINDING, VERSION])


def find_watch(enable: bool) -> bytes:
    return encode_single_byte(GROUP_SETTING, 0x0B, 0x01 if enable else 0x00)


PUSH_SWITCH_SLOTS = [
    "call", "sms", "wechat", "qq", "facebook", "twitter", "skype", "line",
    "whatsapp", "kakaotalk", "instagram", "linkedin", "snapchat", "tiktok",
    "telegram", "ok_ru", "vk", "tenchat", "viber", "messenger",
]


def enable_push_categories(states: bytes | None = None) -> bytes:
    """Build the 0x12/0x07 per-app push-switch write.

    The vendor app always sends the first 11 slots, then appends slots 12-20
    only when the watch's 1A/04 readback reported enough bytes to support them.
    With no readback available, send the 11-slot minimum (states=None).
    """
    return encode_command(GROUP_SETTING, 0x07, states if states is not None else bytes([1] * 11))


def enable_all_push_categories() -> bytes:
    return enable_push_categories()


def parse_push_switches(payload: bytes) -> dict[str, bool]:
    """Parse a 1A/04 push-switch readback: one 0x00/0x01 byte per app slot."""
    return {
        slot: payload[i] == 0x01
        for i, slot in enumerate(PUSH_SWITCH_SLOTS)
        if i < len(payload)
    }


def set_step_goal(steps: int) -> bytes:
    return encode_command(GROUP_SETTING, 0x03, steps.to_bytes(4, "big"))


NOTIFICATION_ICONS = {
    "sms": 1, "qq": 2, "wechat": 3, "facebook": 4, "twitter": 5,
    "skype": 6, "line": 7, "whatsapp": 8, "kakaotalk": 9, "snapchat": 10,
    "tiktok": 11, "instagram": 16, "linkedin": 17, "telegram": 18,
    "ok_ru": 19, "vk": 20, "ten_chat": 21, "viber": 22,
    "facebook_messenger": 23,
}


def phone_type_android() -> bytes:
    return encode_command(GROUP_SETTING, KEY_PHONE_TYPE, b"\x01")


def time_sync(moment: datetime | None = None) -> bytes:
    """Build the packed XFKJ time-sync payload.

    Packed integer layout: seconds bits 0-5, minute 6-11, hour 12-16,
    day 17-21, month 22-25, and year-offset-from-2000 bits 26-31.
    """
    moment = moment or datetime.now()
    packed = (
        (moment.second & 0x3F)
        | ((moment.minute & 0x3F) << 6)
        | ((moment.hour & 0x1F) << 12)
        | ((moment.day & 0x1F) << 17)
        | ((moment.month & 0x0F) << 22)
        | (((moment.year - 2000) & 0x3F) << 26)
    )
    return encode_command(GROUP_SETTING, KEY_SYNC_TIME, packed.to_bytes(4, "big"))


def set_language(language_code: int) -> bytes:
    return encode_single_byte(GROUP_SETTING, KEY_LANGUAGE, language_code)


def get_info_by_key(key: int) -> bytes:
    return encode_command(GROUP_SET_INFO_BY_KEY, key)


def _schedule_payload(enabled: bool, start_minutes: int, end_minutes: int) -> bytes:
    """Shared 5-byte schedule layout used by DND, sleep-times and raise-to-wake.

    [enabled, start_hi, start_lo, end_hi, end_lo] with times as minutes since
    midnight. Cross-validated against the Gadgetbridge FitPro implementation.
    """
    for name, value in (("start_minutes", start_minutes), ("end_minutes", end_minutes)):
        if not 0 <= value < 24 * 60:
            raise ValueError(f"{name} must be minutes since midnight")
    return bytes(
        [1 if enabled else 0]
        + list(start_minutes.to_bytes(2, "big"))
        + list(end_minutes.to_bytes(2, "big"))
    )


def dnd_schedule(enabled: bool, start_minutes: int = 0, end_minutes: int = 0) -> bytes:
    """Do-not-disturb window (key 0x14). Passing enabled=False zeroes the window."""
    return encode_command(
        GROUP_SETTING, 0x14, _schedule_payload(enabled, start_minutes, end_minutes)
    )


def sleep_times(enabled: bool, start_minutes: int = 0, end_minutes: int = 0) -> bytes:
    """Sleep-time window (key 0x0F), same layout as DND."""
    return encode_command(
        GROUP_SETTING, 0x0F, _schedule_payload(enabled, start_minutes, end_minutes)
    )


def display_on_lift(enabled: bool, start_minutes: int = 0, end_minutes: int = 0) -> bytes:
    """Raise-to-wake window (key 0x09), same layout as DND."""
    return encode_command(
        GROUP_SETTING, 0x09, _schedule_payload(enabled, start_minutes, end_minutes)
    )


def watch_remind(
    shock: bool = True,
    bright: bool = True,
    sleep: bool = True,
    heart: bool = True,
) -> bytes:
    """Watch-remind toggles (key 0x08): [shock, bright, sleep, heart].

    Vendor getSetWatchRemindValue — four independent switches for the
    in-watch measurement/reminder feedback, not notification vibration.
    """
    return encode_command(
        GROUP_SETTING, 0x08, bytes([shock, bright, sleep, heart])
    )


def device_vibrations(enabled: bool) -> bytes:
    """Deprecated alias kept for callers; maps to all-on/all-off watch remind."""
    return watch_remind(enabled, enabled, enabled, enabled)


def wear_location(on_right_wrist: bool) -> bytes:
    """Wrist location (key 0x06): stock app sends 0x00 left / 0x01 right."""
    return encode_single_byte(GROUP_SETTING, 0x06, 1 if on_right_wrist else 0)


def user_data(
    *,
    male: bool,
    age: int,
    height_cm: int,
    weight_kg: int,
    imperial: bool = False,
) -> bytes:
    """User profile (key 0x04) as a 4-byte packed bitfield.

    Layout (big-endian u32): gender bit31, age bits24-30, height_cm bits15-23,
    weight_kg bits5-14, unit bits0-4 (1 metric, 2 imperial). Bit layout
    recovered from the Gadgetbridge FitPro implementation.
    """
    if not 0 <= age <= 0x7F:
        raise ValueError("age must fit in 7 bits")
    if not 0 <= height_cm <= 0x1FF:
        raise ValueError("height_cm must fit in 9 bits")
    if not 0 <= weight_kg <= 0x3FF:
        raise ValueError("weight_kg must fit in 10 bits")
    packed = (
        ((1 if male else 0) << 31)
        | (age << 24)
        | (height_cm << 15)
        | (weight_kg << 5)
        | (2 if imperial else 1)
    )
    return encode_command(GROUP_SETTING, 0x04, packed.to_bytes(4, "big"))


def alarm(moment: datetime, repetition: int = 0, slot: int = 0) -> bytes:
    """One 5-byte packed alarm entry (key 0x02); concatenate up to 8 entries.

    Vendor layout (getSetAlarmValue, big-endian u40): weekday-mask bits0-6,
    slot-number bits11-13, minute bits14-19, hour bits20-24, day bits25-29,
    month bits30-33, year-2000 bits34-39. Bits 7-10 unused.
    """
    if not 0 <= repetition <= 0x7F:
        raise ValueError("repetition weekday mask must fit in 7 bits")
    if not 0 <= slot <= 7:
        raise ValueError("slot must be 0-7")
    packed = (
        repetition
        | (slot << 11)
        | ((moment.minute & 0x3F) << 14)
        | ((moment.hour & 0x1F) << 20)
        | ((moment.day & 0x1F) << 25)
        | ((moment.month & 0x0F) << 30)
        | (((moment.year - 2000) & 0x3F) << 34)
    )
    return encode_command(GROUP_SETTING, 0x02, packed.to_bytes(5, "big"))


def weather(min_c: int, max_c: int, condition_code: int, unit_fahrenheit: bool = False) -> bytes:
    """Current weather (key 0x20): [min, max, condition_code, unit] bytes."""
    return encode_command(
        GROUP_SETTING,
        0x20,
        bytes([min_c & 0xFF, max_c & 0xFF, condition_code & 0xFF, 1 if unit_fahrenheit else 0]),
    )


def auto_heart_rate(
    enabled: bool,
    sleep_tracking: bool,
    interval_minutes: int,
    start_minutes: int,
    end_minutes: int,
) -> bytes:
    """Automatic heart-rate sampling (key 0x16): 8-byte schedule payload."""
    if not 0 <= interval_minutes <= 0xFFFF:
        raise ValueError("interval_minutes must fit in two bytes")
    payload = (
        bytes([1 if enabled else 0, 1 if sleep_tracking else 0])
        + interval_minutes.to_bytes(2, "big")
        + start_minutes.to_bytes(2, "big")
        + end_minutes.to_bytes(2, "big")
    )
    return encode_command(GROUP_SETTING, 0x16, payload)


def long_sit_reminder(
    enabled: bool,
    threshold_index: int = 4,
    start_hour: int = 8,
    end_hour: int = 16,
) -> bytes:
    """Sedentary reminder (key 0x05).

    Enabled payload: [0, 1, 0, 0x96, threshold, start_h, end_h, 0x7F].
    Disabled: fixed 8-byte constant recovered from the Gadgetbridge source.
    """
    if not enabled:
        return encode_command(GROUP_SETTING, 0x05, bytes([0, 0, 0, 0x96, 4, 8, 0x16, 0x7F]))
    for name, value in (("start_hour", start_hour), ("end_hour", end_hour)):
        if not 0 <= value <= 23:
            raise ValueError(f"{name} must be 0-23")
    if not 0 <= threshold_index <= 0xFF:
        raise ValueError("threshold_index must fit in one byte")
    return encode_command(
        GROUP_SETTING, 0x05, bytes([0, 1, 0, 0x96, threshold_index, start_hour, end_hour, 0x7F])
    )


def notification_push(text: str, app_id: int, *, max_chars: int = 300) -> bytes:
    """Encode a notification push payload as [app_id, 0, 0] + UTF-8 text."""
    if not 0 <= app_id <= 0xFF:
        raise ValueError("app_id must fit in one byte")
    body = bytes([app_id, 0, 0]) + text[:max_chars].encode("utf-8")
    return encode_command(GROUP_SETTING, KEY_NOTIFY_MESSAGE_PUSH, body)


def phone_call_push(payload: bytes) -> bytes:
    return encode_command(GROUP_SETTING, KEY_PHONE_CALL_PUSH, payload)


def timestamp_response(epoch_seconds: int | None = None, tz_offset_seconds: int = 0) -> bytes:
    """Encode the response to the watch's timestamp request."""
    if epoch_seconds is None:
        epoch_seconds = int(datetime.now(tz=timezone.utc).timestamp())
    payload = epoch_seconds.to_bytes(4, "big", signed=False) + tz_offset_seconds.to_bytes(
        4, "big", signed=True
    )
    return encode_command(GROUP_DEVICE_CONTROL_APP, KEY_TIMESTAMP_RESPONSE, payload)


def dial_clock_info_request() -> bytes:
    return encode_command(GROUP_DIAL_READ, 0x02)


def dial_update_start(flags: bytes, metadata: bytes, extra: bytes = b"") -> bytes:
    if len(flags) != 2:
        raise ValueError("dial update flags must contain exactly two bytes")
    return encode_command(GROUP_DIAL_UPDATE, 0x02, flags + metadata + extra)


def dial_update_chunk(chunk: bytes) -> bytes:
    return encode_command(GROUP_DIAL_UPDATE, 0x01, chunk)


def dial_update_finish(checksum_or_payload: bytes) -> bytes:
    return encode_command(GROUP_DIAL_UPDATE, 0x03, checksum_or_payload)


def enter_ota_mode() -> bytes:
    """Dangerous command constructor retained for documentation/tests, not safe probing."""
    return encode_command(GROUP_SETTING, KEY_ENTER_OTA_MODE)


# Static app icon IDs used by the stock notification forwarder.
NOTIFICATION_APP_IDS = NOTIFICATION_ICONS


def call_state_push(state: int, display_name_or_number: str = "") -> bytes:
    """Encode a phone-call push payload (key 0x11).

    Vendor layout (NotifyService case CALL): [state, 0x00] + UTF-8 caller —
    a TWO-byte prefix, unlike Gadgetbridge's three-byte variant. States:
    1 = incoming, 2 = missed/cancelled, 0 = ended.
    """
    if not 0 <= state <= 0xFF:
        raise ValueError("state must fit in one byte")
    return phone_call_push(bytes([state, 0]) + display_name_or_number.encode("utf-8"))


def call_end_push() -> bytes:
    """Encode the call-ended push: [0x00, 0x00] per the vendor source."""
    return phone_call_push(b"\x00\x00")


def parse_hr_measurement(frame_payload: bytes) -> dict:
    """Decode a heart-rate/blood-pressure/SpO2 measurement report (0x15 key 0x0E).

    Byte offsets are relative to the full frame (header included), matching the
    Gadgetbridge handler: spo2 at 13, epoch seconds u32BE at 12-15 (note the
    overlap: spo2 shares the high byte position), pressure high/low at 17/18,
    heart rate at 19. Kept as factual offsets despite the odd overlap.
    """
    if len(frame_payload) < 20:
        raise ValueError("hr measurement too short")
    return {
        "heart_rate": frame_payload[19],
        "pressure_high": frame_payload[17],
        "pressure_low": frame_payload[18],
        "spo2": frame_payload[13],
    }


def sum16(data: bytes) -> int:
    """Additive 16-bit checksum used by the static dial/file transfer code."""
    return sum(data) & 0xFFFF


def sum32(data: bytes) -> int:
    """Additive 32-bit file checksum used by the static finish/start payloads."""
    return sum(data) & 0xFFFFFFFF


def dial_start_frame(source_type: int = 0x04) -> bytes:
    """Encode the group-31 key-2 dial-transfer start frame.

    Payload layout confirmed from real captures (openwatch-LY736D project):
    [source_type, 0x00, 0xFF, 0xFF, 0xFF]. Source types: 0x01 preset theme,
    0x04 custom photo.
    """
    if not 0 <= source_type <= 0xFF:
        raise ValueError("source_type must fit in one byte")
    return encode_command(
        GROUP_DIAL_UPDATE, 0x02, bytes([source_type, 0x00, 0xFF, 0xFF, 0xFF])
    )


def dial_chunk_frame(sequence: int, chunk: bytes) -> bytes:
    """Encode a group-31 key-1 dial data frame.

    Payload layout per real captures: sequence(u16 BE) + raw chunk bytes with
    NO per-chunk checksum. Chunks carry 202 data bytes in the reference flow.
    The earlier static-analysis guess of a trailing sum16 is superseded by the
    capture evidence.
    """
    if not 0 <= sequence <= 0xFFFF:
        raise ValueError("sequence must fit in two bytes")
    return dial_update_chunk(sequence.to_bytes(2, "big") + chunk)


def dial_finish_frame(file_data: bytes) -> bytes:
    """Encode group-31 key-3 finish payload: length(u32 BE) + byte sum(u32 BE)."""
    payload = len(file_data).to_bytes(4, "big") + sum32(file_data).to_bytes(4, "big")
    return dial_update_finish(payload)


def file_start_frame(file_data: bytes) -> bytes:
    """Encode group-34 key-2 generic-file start payload."""
    payload = len(file_data).to_bytes(4, "big") + sum32(file_data).to_bytes(4, "big")
    return encode_command(GROUP_FILE_SEND, 0x02, payload)


def file_chunk_frame(sequence: int, chunk: bytes) -> bytes:
    """Encode group-34 key-1 generic-file data payload."""
    if not 0 <= sequence <= 0xFFFF:
        raise ValueError("sequence must fit in two bytes")
    body = sequence.to_bytes(2, "big") + chunk
    return encode_command(GROUP_FILE_SEND, 0x01, body + sum16(body).to_bytes(2, "big"))


def file_finish_frame() -> bytes:
    return encode_command(GROUP_FILE_SEND, 0x03)


@dataclass(frozen=True, slots=True)
class ScheduleState:
    """Decoded [enabled, start_minutes, end_minutes] schedule payload."""

    enabled: bool
    start_minutes: int
    end_minutes: int

    @classmethod
    def decode(cls, payload: bytes) -> ScheduleState:
        if len(payload) != 5:
            raise ValueError(f"schedule payload is 5 bytes, got {len(payload)}")
        return cls(
            enabled=payload[0] != 0,
            start_minutes=int.from_bytes(payload[1:3], "big"),
            end_minutes=int.from_bytes(payload[3:5], "big"),
        )

    def window_hhmm(self) -> str:
        start = f"{self.start_minutes // 60:02d}:{self.start_minutes % 60:02d}"
        end = f"{self.end_minutes // 60:02d}:{self.end_minutes % 60:02d}"
        return f"{start}-{end}"


def parse_dial_info(payload: bytes) -> dict:
    """Decode the dial-info response (group 0x20 key 0x02).

    Live capture on LJ737(D): [u16 prefix][w16BE][h16BE] then length-prefixed
    strings (LCD name "P36", board tag "LJ736") and a binary tail.
    """
    if len(payload) < 7:
        raise ValueError("dial-info payload too short")
    width = int.from_bytes(payload[2:4], "big")
    height = int.from_bytes(payload[4:6], "big")
    strings = []
    pos = 6
    while pos < len(payload):
        size = payload[pos]
        if size == 0 or pos + 1 + size > len(payload):
            break
        strings.append(payload[pos + 1 : pos + 1 + size].decode("ascii", errors="replace"))
        pos += 1 + size
    return {
        "width": width,
        "height": height,
        "strings": strings,
        "tail": payload[pos:].hex(),
        "raw": payload.hex(),
    }


def decode_packed_date(payload: bytes) -> tuple[int, int, int]:
    """Decode the 2-byte packed date found at the start of activity payloads.

    Bits: day 0-4, month 5-8, year-offset-from-2000 bits 9-15.
    Returns (year, month, day).
    """
    if len(payload) < 2:
        raise ValueError("packed date needs two bytes")
    value = int.from_bytes(payload[:2], "big")
    day = value & 0x1F
    month = (value >> 5) & 0x0F
    year = (value >> 9) + 2000
    return (year, month, day)


@dataclass(frozen=True, slots=True)
class StepSample:
    """One 5-minute activity interval decoded from a step-data stream."""

    steps: int
    calories: int
    activity_kind: int
    duration_units: int
    distance: int
    encoded_time: int

    @property
    def seconds_of_day(self) -> int:
        # encoded_time counts 15-minute units since midnight.
        total_minutes = self.encoded_time * 15
        return (total_minutes // 60) * 3600 + (total_minutes % 60) * 60


@dataclass(frozen=True, slots=True)
class SleepSample:
    """One 15-minute sleep interval decoded from a sleep-data stream."""

    activity_kind: int
    encoded_time: int

    @property
    def seconds_of_day(self) -> int:
        # encoded_time counts minutes since midnight.
        return (self.encoded_time // 60) * 3600 + (self.encoded_time % 60) * 60


def parse_step_data_payload(payload: bytes) -> dict:
    """Decode a group-0x15 key-0x02 step-data payload.

    Layout (vendor BaseReceiveData.Sport case 2): bytes 8-9 packed date,
    byte 10 unknown, byte 11 record count, then 8-byte records from byte 12:
    steps bits52+, duration bits48-51, distance bits32-47,
    encoded_time(15min units) bits21-31, mode bits19-20, calories bits0-18.
    """
    if len(payload) < 12:
        raise ValueError("step-data payload too short")
    year, month, day = decode_packed_date(payload[8:10])
    samples = []
    pos = 12
    while pos + 8 <= len(payload):
        data = int.from_bytes(payload[pos : pos + 8], "big")
        samples.append(
            StepSample(
                steps=abs(data >> 52),
                calories=data & 0x7FFFF,
                activity_kind=(data >> 19) & 0x3,
                duration_units=(data >> 48) & 0xF,
                distance=(data >> 32) & 0xFFFF,
                encoded_time=(data >> 21) & 0x7FF,
            )
        )
        pos += 8
    return {"date": (year, month, day), "samples": samples}


def parse_sleep_data_payload(payload: bytes) -> dict:
    """Decode a group-0x15 key-0x03 sleep-data payload.

    Layout (vendor Sport case 3): bytes 8-9 packed date, byte 10 unknown,
    byte 11 record count, then 4-byte records: offset_minutes u16, unused u8,
    sleep_type u8.
    """
    if len(payload) < 12:
        raise ValueError("sleep-data payload too short")
    year, month, day = decode_packed_date(payload[8:10])
    samples = []
    pos = 12
    while pos + 4 <= len(payload):
        data = int.from_bytes(payload[pos : pos + 4], "big")
        samples.append(
            SleepSample(
                activity_kind=data & 0xFF,
                encoded_time=(data >> 16) & 0xFFFF,
            )
        )
        pos += 4
    return {"date": (year, month, day), "samples": samples}


def parse_hr_history_payload(payload: bytes) -> dict:
    """Decode a group-0x15 key-0x04 heart-rate history payload.

    Layout (vendor Sport case 4): bytes 8-9 packed date, byte 10 unknown,
    byte 11 record count, then 5-byte records: seconds_since_midnight u32BE,
    heart_rate u8.
    """
    if len(payload) < 12:
        raise ValueError("hr-history payload too short")
    year, month, day = decode_packed_date(payload[8:10])
    samples = []
    pos = 12
    while pos + 5 <= len(payload):
        samples.append(
            {
                "seconds_of_day": int.from_bytes(payload[pos : pos + 4], "big"),
                "heart_rate": payload[pos + 4],
            }
        )
        pos += 5
    return {"date": (year, month, day), "samples": samples}


def parse_day_totals_payload(payload: bytes) -> dict:
    """Decode a group-0x15 key-0x0C day-summary payload.

    Layout: bytes 10-13 steps u32BE, bytes 14-17 distance u32BE, bytes 18-19
    calories u16BE (Gadgetbridge reads exactly two bytes at offset 18).
    Note: a live factory-reset watch answered with a 12-byte all-zero payload,
    which appears to be an empty-day marker rather than the full record.
    """
    if len(payload) < 20:
        raise ValueError("day-totals payload too short")
    return {
        "steps": int.from_bytes(payload[10:14], "big"),
        "distance": int.from_bytes(payload[14:18], "big"),
        "calories": int.from_bytes(payload[18:20], "big"),
    }


def parse_status_code(packet_or_frame: XfkjCdPacket | bytes) -> int:
    """Parse the common dial/file status response code from a 0xCD frame/payload.

    Returns a signed big-endian 32-bit integer from the first four payload bytes.
    Status meanings are documented in protocol/xfkj-cd.yaml.
    """
    frame = (
        packet_or_frame
        if isinstance(packet_or_frame, XfkjCdPacket)
        else XfkjCdPacket.decode(packet_or_frame)
    )
    if len(frame.payload) < 4:
        raise ValueError("status payload must contain at least four bytes")
    return int.from_bytes(frame.payload[:4], "big", signed=True)
