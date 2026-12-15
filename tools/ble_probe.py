#!/usr/bin/env python3
"""Read-first BLE research probe for owner-controlled smartwatches.

The default scan output redacts addresses. Use --show-addresses only in a local
terminal; never paste full addresses into public issues, docs, commits, or pull
requests.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import os
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from bleak import BleakClient, BleakScanner
from bleak.exc import BleakError
from bleak.backends.characteristic import BleakGATTCharacteristic
from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData

try:
    from tools import xfkj_cd
except ModuleNotFoundError:  # direct execution as tools/ble_probe.py
    import xfkj_cd

DT78_SERVICE = "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
DT78_WRITE = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"
DT78_NOTIFY = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"

PROFILES = {
    "xfkj": {
        "service": xfkj_cd.SERVICE_MAIN,
        "write": xfkj_cd.CHAR_WRITE,
        "notify": xfkj_cd.CHAR_NOTIFY,
    },
    "dt78": {
        "service": DT78_SERVICE,
        "write": DT78_WRITE,
        "notify": DT78_NOTIFY,
    },
}

UUID_LABELS = {
    xfkj_cd.SERVICE_MAIN: "xfkj-fitpro-main",
    "6e400001-b5a3-f393-e0a9-e50e24dcca9d": "xfkj-legacy-nus-d",
    DT78_SERVICE: "dt78-nus-e-reference",
    "6e40ff01-b5a3-f393-e0a9-e50e24dcca9e": "nordic-style-ota-e",
    "0000180a-0000-1000-8000-00805f9b34fb": "device-information",
    "0000180f-0000-1000-8000-00805f9b34fb": "battery",
    "00001810-0000-1000-8000-00805f9b34fb": "dial-upgrade-reused-uuid",
    "00010203-0405-0607-0809-0a0b0c0d1912": "telink-ota",
    "0000ffff-0000-1000-8000-00805f9b34fb": "yichip-ota",
    "5833ff01-9b8b-5191-6142-22a4536ef123": "phy-ota",
    "0000ae00-0000-1000-8000-00805f9b34fb": "jieli-rcsp-ota",
    "0000ae01-0000-1000-8000-00805f9b34fb": "jieli-rcsp-write",
    "0000ae02-0000-1000-8000-00805f9b34fb": "jieli-rcsp-notify",
    "0000fee7-0000-1000-8000-00805f9b34fb": "tencent-wechat",
    "0000fec7-0000-1000-8000-00805f9b34fb": "tencent-write",
    "0000fec8-0000-1000-8000-00805f9b34fb": "tencent-indicate",
    "0000fec9-0000-1000-8000-00805f9b34fb": "tencent-read",
    "00003802-0000-1000-8000-00805f9b34fb": "unknown-vendor-3802",
    "00004a02-0000-1000-8000-00805f9b34fb": "unknown-vendor-4a02",
    "6e400004-b5a3-f393-e0a9-e50e24dcca9d": "xfkj-aux-0004",
    "00001234-0000-1000-8000-00805f9b34fb": "onmicro-ota",
    "0000d0ff-3c17-d293-8e48-14fe2e4da212": "realtek-or-telink-version-service",
    "00006287-3c17-d293-8e48-14fe2e4da212": "realtek-dfu",
    "0000fee7-0000-1000-8000-00805f9b34fb": "tencent-style-pairing",
}

UUID_CHARACTERISTIC_LABELS = {
    xfkj_cd.CHAR_WRITE: "xfkj-write",
    xfkj_cd.CHAR_NOTIFY: "xfkj-notify",
    xfkj_cd.CHAR_ALIPAY_WRITE: "xfkj-alipay-write",
    DT78_WRITE: "dt78-write",
    DT78_NOTIFY: "dt78-notify",
    "00002a26-0000-1000-8000-00805f9b34fb": "firmware-revision",
    "00002a27-0000-1000-8000-00805f9b34fb": "hardware-revision",
    "00002a28-0000-1000-8000-00805f9b34fb": "software-or-feature-flags",
    "00002a2a-0000-1000-8000-00805f9b34fb": "device-name",
    "00002a19-0000-1000-8000-00805f9b34fb": "battery-level",
}

FITPRO_MANUFACTURER_ID = 0x050B


@dataclass(slots=True)
class SeenDevice:
    address: str
    name: str
    rssi: int | None
    service_uuids: list[str]
    manufacturer_data: dict[str, str]
    tx_power: int | None
    signatures: list[str]


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def load_dotenv(path: Path | None = None) -> None:
    """Load simple KEY=VALUE pairs from a local .env without adding a dependency."""
    env_path = path or project_root() / ".env"
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def redact_address(address: str) -> str:
    parts = address.upper().split(":")
    if len(parts) != 6:
        return "<redacted-non-mac>"
    return ":".join([*parts[:3], "xx", "xx", "xx"])


def parse_hex_payload(text: str) -> bytes:
    cleaned = "".join(ch for ch in text if ch not in " \t\r\n:_-")
    if not cleaned or len(cleaned) % 2:
        raise ValueError("hex payload must contain an even, non-zero number of hex digits")
    try:
        return bytes.fromhex(cleaned)
    except ValueError as exc:
        raise ValueError(f"invalid hex payload: {exc}") from exc


def manufacturer_hex(data: dict[int, bytes]) -> dict[str, str]:
    return {f"0x{key:04x}": value.hex(" ") for key, value in sorted(data.items())}


def classify_advertisement(
    service_uuids: list[str], manufacturer_data: dict[int, bytes]
) -> list[str]:
    signatures = [UUID_LABELS[uuid] for uuid in service_uuids if uuid in UUID_LABELS]
    if FITPRO_MANUFACTURER_ID in manufacturer_data:
        signatures.append("fitpro-manufacturer-id-0x050b")
    return sorted(set(signatures))


def uuid_label(uuid: str) -> str:
    return UUID_LABELS.get(uuid) or UUID_CHARACTERISTIC_LABELS.get(uuid) or ""


async def scan_devices(args: argparse.Namespace) -> int:
    seen: dict[str, SeenDevice] = {}

    def detection_callback(device: BLEDevice, advertisement: AdvertisementData) -> None:
        name = device.name or advertisement.local_name or ""
        if args.name_prefix and not name.lower().startswith(args.name_prefix.lower()):
            return
        service_uuids = sorted(uuid.lower() for uuid in (advertisement.service_uuids or []))
        seen[device.address.upper()] = SeenDevice(
            address=device.address.upper(),
            name=name,
            rssi=advertisement.rssi,
            service_uuids=service_uuids,
            manufacturer_data=manufacturer_hex(advertisement.manufacturer_data or {}),
            tx_power=advertisement.tx_power,
            signatures=classify_advertisement(service_uuids, advertisement.manufacturer_data or {}),
        )

    scanner = BleakScanner(detection_callback=detection_callback)
    await scanner.start()
    try:
        await asyncio.sleep(args.timeout)
    finally:
        await scanner.stop()

    rows = sorted(seen.values(), key=lambda item: (item.rssi is None, item.rssi or 0), reverse=True)
    if args.matches_only:
        rows = [row for row in rows if row.signatures]
    if args.json:
        output = []
        for row in rows:
            item = asdict(row)
            if not args.show_addresses:
                item["address"] = redact_address(row.address)
            output.append(item)
        print(json.dumps(output, indent=2))
        return 0

    if not rows:
        print(
            "No BLE advertisements observed."
            if not args.matches_only
            else "No matching devices observed."
        )
        return 1

    for row in rows:
        address = row.address if args.show_addresses else redact_address(row.address)
        name = row.name or "<unnamed>"
        rssi = f"{row.rssi} dBm" if row.rssi is not None else "rssi?"
        marker = " [MATCH]" if row.signatures else ""
        print(f"{address}  {rssi:>10}  {name}{marker}")
        if row.signatures:
            print(f"  signatures: {', '.join(row.signatures)}")
        if row.service_uuids:
            print(f"  services: {', '.join(row.service_uuids)}")
        if row.manufacturer_data:
            for company, payload in row.manufacturer_data.items():
                print(f"  manufacturer {company}: {payload}")
    print("\nAddress output is redacted by default; use --show-addresses only locally.")
    return 0


def iter_characteristics(client: BleakClient):
    for service in client.services:
        for characteristic in service.characteristics:
            yield service, characteristic


def bluez_device_path(address: str, adapter: str = "hci0") -> str:
    return f"/org/bluez/{adapter}/dev_{address.replace(':', '_').upper()}"


def force_le_bearer(address: str) -> None:
    """Force the LE bearer on dual-mode BR/EDR+BLE devices under BlueZ.

    These watches share one public address across both transports and BlueZ
    prefers classic, so a plain Connect never raises the LE link and GATT
    discovery silently yields zero services. ConnectProfile aimed at a GATT
    service UUID forces the LE bearer up. See
    docs/research/2026-12-14-live-fingerprint.md.
    """
    subprocess.Popen(
        [
            "gdbus", "call", "--system", "--dest", "org.bluez",
            "--object-path", bluez_device_path(address),
            "--method", "org.bluez.Device1.ConnectProfile",
            "0000180a-0000-1000-8000-00805f9b34fb",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


async def _connect_le_raw(address: str, timeout: float) -> BleakClient:
    """Connect with the dual-mode LE workaround; caller owns disconnect.

    These watches vanish from BlueZ seconds after scanning stops and reject
    connect attempts unless the LE bearer is forced first via ConnectProfile.
    Keep an active scanner running through the whole sequence so BlueZ never
    evicts the device object mid-connect.
    """
    found: dict[str, BLEDevice] = {}
    seen = asyncio.Event()

    def _on_detect(dev: BLEDevice, _adv) -> None:
        if dev.address.upper() == address.upper():
            found["device"] = dev
            seen.set()

    scanner = BleakScanner(detection_callback=_on_detect)
    await scanner.start()
    try:
        try:
            await asyncio.wait_for(seen.wait(), timeout=min(timeout, 12.0))
        except TimeoutError as exc:
            raise BleakError(
                f"cannot connect to {address}: device not visible to BlueZ. "
                "Wake the watch screen and retry."
            ) from exc
        # synchronous force: wait for ConnectProfile to raise the LE bearer
        with contextlib.suppress(Exception):
            subprocess.run(
                [
                    "gdbus", "call", "--system", "--dest", "org.bluez",
                    "--object-path", bluez_device_path(address),
                    "--method", "org.bluez.Device1.ConnectProfile",
                    "0000180a-0000-1000-8000-00805f9b34fb",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=10,
            )
        manual = BLEDevice(address, None, {"path": bluez_device_path(address)})
        client = BleakClient(manual, timeout=timeout)
        last_exc: Exception | None = None
        for _attempt in range(4):
            try:
                await client.connect()
                break
            except Exception as exc:
                last_exc = exc
                await asyncio.sleep(1.2)
        else:
            raise BleakError(f"connect failed after retries: {last_exc}")
        return client
    finally:
        with contextlib.suppress(Exception):
            await scanner.stop()


@contextlib.asynccontextmanager
async def connect_le(address: str, timeout: float = 25.0):
    """Async context manager around the dual-mode-aware LE connect."""
    client = await _connect_le_raw(address, timeout)
    try:
        yield client
    finally:
        with contextlib.suppress(Exception):
            await client.disconnect()



async def print_services(args: argparse.Namespace) -> int:
    async with connect_le(args.address) as client:
        print(f"connected={client.is_connected} address=<supplied-locally>")
        try:
            mtu = getattr(client, "mtu_size", None)
            if mtu:
                print(f"mtu={mtu}")
        except Exception:
            pass
        for service in client.services:
            label = f" ({uuid_label(service.uuid)})" if uuid_label(service.uuid) else ""
            print(f"service {service.uuid}{label}")
            for char in service.characteristics:
                props = ",".join(char.properties)
                char_label = f" ({uuid_label(char.uuid)})" if uuid_label(char.uuid) else ""
                print(f"  char {char.uuid} props={props}{char_label}")
                for descriptor in char.descriptors:
                    print(f"    desc {descriptor.uuid}")
        if args.read_device_info:
            await read_standard_device_info(client)
    return 0


async def read_standard_device_info(client: BleakClient) -> None:
    readable_names = {
        "00002a29-0000-1000-8000-00805f9b34fb": "manufacturer",
        "00002a24-0000-1000-8000-00805f9b34fb": "model",
        "00002a25-0000-1000-8000-00805f9b34fb": "serial",
        "00002a26-0000-1000-8000-00805f9b34fb": "firmware_revision",
        "00002a27-0000-1000-8000-00805f9b34fb": "hardware_revision",
        "00002a28-0000-1000-8000-00805f9b34fb": "software_or_feature_flags",
        "00002a2a-0000-1000-8000-00805f9b34fb": "device_name",
    }
    for uuid, label in readable_names.items():
        try:
            value = await client.read_gatt_char(uuid)
        except Exception:
            continue
        printable = value.decode("utf-8", errors="replace").strip("\x00\ufffd ")
        print(f"device-info {label}: {printable!r} hex={value.hex(' ')}")


async def listen_notifications(args: argparse.Namespace) -> int:
    def handler(characteristic: BleakGATTCharacteristic, data: bytearray) -> None:
        payload = bytes(data)
        suffix = ""
        if payload and payload[0] in (xfkj_cd.HEAD, xfkj_cd.ACK_HEAD):
            suffix = " [candidate-xfkj-frame]"
        print(f"notify {characteristic.uuid}: {payload.hex(' ')}{suffix}")

    async with connect_le(args.address) as client:
        subscribed = 0
        for _service, char in iter_characteristics(client):
            if "notify" in char.properties or "indicate" in char.properties:
                try:
                    await client.start_notify(char.uuid, handler)
                    subscribed += 1
                    print(f"subscribed {char.uuid}")
                except Exception as exc:
                    print(f"subscribe-failed {char.uuid}: {exc}", file=sys.stderr)
        if subscribed == 0:
            print("No notifiable/indicatable characteristics found.", file=sys.stderr)
            return 1
        print(f"listening for {args.duration:.1f}s; interact with the watch or phone now")
        await asyncio.sleep(args.duration)
    return 0


FINGERPRINT_READS = {
    "firmware_revision": "00002a26-0000-1000-8000-00805f9b34fb",
    "hardware_revision": "00002a27-0000-1000-8000-00805f9b34fb",
    "software_or_feature_flags": "00002a28-0000-1000-8000-00805f9b34fb",
    "device_name": "00002a2a-0000-1000-8000-00805f9b34fb",
    "manufacturer": "00002a29-0000-1000-8000-00805f9b34fb",
    "model": "00002a24-0000-1000-8000-00805f9b34fb",
    "battery_level": "00002a19-0000-1000-8000-00805f9b34fb",
}

PLATFORM_SERVICES = {
    "00010203-0405-0607-0809-0a0b0c0d1912": "telink",
    "0000ffff-0000-1000-8000-00805f9b34fb": "yichip",
    "5833ff01-9b8b-5191-6142-22a4536ef123": "phy",
    "0000ae00-0000-1000-8000-00805f9b34fb": "jieli",
    "00001234-0000-1000-8000-00805f9b34fb": "onmicro",
    "0000d0ff-3c17-d293-8e48-14fe2e4da212": "realtek-or-telink",
}


async def fingerprint_device(args: argparse.Namespace) -> int:
    """Passive + read-only device fingerprint, saved redacted to artifacts/captures."""
    report: dict[str, object] = {
        "evidence": "live-read-only",
        "connected": False,
        "services": [],
        "reads": {},
        "platform_hints": [],
        "has_xfkj_service": False,
    }
    async with connect_le(args.address) as client:
        report["connected"] = bool(client.is_connected)
        mtu = getattr(client, "mtu_size", None)
        if mtu:
            report["mtu"] = mtu
        for service in client.services:
            svc_uuid = service.uuid.lower()
            svc_entry = {
                "uuid": svc_uuid,
                "label": uuid_label(svc_uuid),
                "characteristics": [
                    {
                        "uuid": char.uuid.lower(),
                        "label": uuid_label(char.uuid.lower()),
                        "properties": sorted(char.properties),
                    }
                    for char in service.characteristics
                ],
            }
            report["services"].append(svc_entry)  # type: ignore[union-attr]
            if svc_uuid in PLATFORM_SERVICES:
                report["platform_hints"].append(  # type: ignore[union-attr]
                    {"service": svc_uuid, "platform": PLATFORM_SERVICES[svc_uuid]}
                )
            if svc_uuid == xfkj_cd.SERVICE_MAIN:
                report["has_xfkj_service"] = True
        for label, uuid in FINGERPRINT_READS.items():
            try:
                value = await client.read_gatt_char(uuid)
            except Exception:
                continue
            report["reads"][label] = {  # type: ignore[index]
                "text": value.decode("utf-8", errors="replace").strip("\x00\ufffd "),
                "hex": value.hex(" "),
            }

    captures = project_root() / "artifacts" / "captures"
    captures.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_path = captures / f"fingerprint-{stamp}.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"connected: {report['connected']}")
    print(f"xfkj-main-service: {report['has_xfkj_service']}")
    if report["platform_hints"]:
        for hint in report["platform_hints"]:  # type: ignore[union-attr]
            print(f"platform-hint: {hint['platform']} ({hint['service']})")
    else:
        print("platform-hint: none detected from services")
    for label, value in report["reads"].items():  # type: ignore[union-attr]
        print(f"read {label}: {value['text']!r}")
    print(f"services: {len(report['services'])}")
    print(f"report saved (gitignored): {out_path.relative_to(project_root())}")
    print("note: report contains no device address; review before sharing anyway")
    return 0


async def write_payload(args: argparse.Namespace) -> int:
    payload = parse_hex_payload(args.hex)
    characteristic = args.characteristic or PROFILES[args.profile]["write"]
    if not args.yes:
        print(
            "Refusing write without --yes. Re-run only when this experiment is intended.",
            file=sys.stderr,
        )
        return 2

    def handler(characteristic: BleakGATTCharacteristic, data: bytearray) -> None:
        print(f"notify {characteristic.uuid}: {bytes(data).hex(' ')}")

    async with connect_le(args.address) as client:
        if args.listen:
            for _service, char in iter_characteristics(client):
                if "notify" in char.properties or "indicate" in char.properties:
                    with contextlib.suppress(Exception):
                        await client.start_notify(char.uuid, handler)
        await client.write_gatt_char(characteristic, payload, response=args.with_response)
        print(f"wrote {len(payload)} bytes to {characteristic}: {payload.hex(' ')}")
        if args.listen:
            await asyncio.sleep(args.listen_duration)
    return 0


def encode_packet(args: argparse.Namespace) -> int:
    if args.kind == "pair":
        payload = xfkj_cd.pair()
    elif args.kind == "phone-type":
        payload = xfkj_cd.phone_type_android()
    elif args.kind == "time-sync":
        payload = xfkj_cd.time_sync(datetime.fromisoformat(args.at) if args.at else None)
    elif args.kind == "language":
        payload = xfkj_cd.set_language(args.language_code)
    elif args.kind == "notification":
        payload = xfkj_cd.notification_push(args.text, args.app_id)
    elif args.kind == "dial-info":
        payload = xfkj_cd.dial_clock_info_request()
    else:
        raise AssertionError(f"unhandled encoder kind {args.kind}")
    print(payload.hex(" "))
    return 0


def resolve_address(args: argparse.Namespace) -> None:
    if getattr(args, "address", None):
        return
    env_address = os.environ.get("WATCH_ADDRESS", "").strip()
    if env_address:
        args.address = env_address
        return
    raise SystemExit("Missing --address and WATCH_ADDRESS is not set locally")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="scan BLE advertisements without connecting")
    scan.add_argument("--timeout", type=float, default=8.0)
    scan.add_argument("--name-prefix", default=os.environ.get("WATCH_NAME_PREFIX", ""))
    scan.add_argument("--matches-only", action="store_true")
    scan.add_argument("--show-addresses", action="store_true")
    scan.add_argument("--json", action="store_true")
    scan.set_defaults(func=scan_devices)

    services = sub.add_parser("services", help="connect and enumerate GATT services")
    services.add_argument("--address")
    services.add_argument("--read-device-info", action="store_true")
    services.set_defaults(func=print_services, needs_address=True)

    listen = sub.add_parser("listen", help="subscribe to notifications for a bounded time")
    listen.add_argument("--address")
    listen.add_argument("--duration", type=float, default=30.0)
    listen.set_defaults(func=listen_notifications, needs_address=True)

    fingerprint = sub.add_parser(
        "fingerprint", help="read-only fingerprint: services, DIS reads, platform hints"
    )
    fingerprint.add_argument("--address")
    fingerprint.set_defaults(func=fingerprint_device, needs_address=True)

    encode = sub.add_parser("encode", help="print a known XFKJ packet as hex without writing it")
    encode.add_argument(
        "kind",
        choices=["pair", "phone-type", "time-sync", "language", "notification", "dial-info"],
    )
    encode.add_argument("--at", help="ISO datetime for time-sync")
    encode.add_argument("--language-code", type=int, default=1)
    encode.add_argument("--app-id", type=int, default=1)
    encode.add_argument("--text", default="foss-watch test")
    encode.set_defaults(func=encode_packet)

    write = sub.add_parser("write", help="write one explicit hex payload; requires --yes")
    write.add_argument("--address")
    write.add_argument("--profile", choices=sorted(PROFILES), default="xfkj")
    write.add_argument("--characteristic", help="override the selected profile's write UUID")
    write.add_argument("--hex", required=True, help="hex bytes, spaces optional")
    write.add_argument("--yes", action="store_true", help="confirm this exact write experiment")
    write.add_argument("--with-response", action="store_true")
    write.add_argument("--listen", action="store_true", help="listen briefly after writing")
    write.add_argument("--listen-duration", type=float, default=5.0)
    write.set_defaults(func=write_payload, needs_address=True)

    return parser


def main() -> int:
    load_dotenv()
    parser = build_parser()
    args = parser.parse_args()
    if getattr(args, "needs_address", False):
        resolve_address(args)
    try:
        return asyncio.run(args.func(args))
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
