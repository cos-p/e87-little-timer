"""Bounded E87 inventory: GATT reads, RCSP authentication, GET queries only.

Does not upload media, set settings, pair/bond, enter test/OTA mode, or flash.
Run with host D-Bus access using the project's virtual environment.
Writes ble-inventory.json (default: evidence/hardware/, which holds the
published capture; pass --out to keep a new capture separate).
"""
import argparse
import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--address", default=os.environ.get("E87_ADDRESS"),
                    help="badge Bluetooth address, e.g. AA:BB:CC:DD:EE:FF (or set E87_ADDRESS)")
parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] / "evidence" / "hardware",
                    help="output directory for ble-inventory.json (default: %(default)s)")
args = parser.parse_args()
if not args.address:
    parser.error("a badge address is required: pass --address AA:BB:CC:DD:EE:FF or set E87_ADDRESS")
ADDRESS = args.address.strip().upper()
if not re.fullmatch(r"([0-9A-F]{2}:){5}[0-9A-F]{2}", ADDRESS):
    parser.error(f"--address {ADDRESS!r} is not a Bluetooth MAC address (AA:BB:CC:DD:EE:FF)")

from bleak import BleakClient, BleakScanner  # noqa: E402  (after --help)
from e87_badge.auth import do_auth  # noqa: E402
from e87_badge.const import AE_WRITE_UUID, ALL_NOTIFY_UUIDS, FD_WRITE_UUID  # noqa: E402
from e87_badge.frame import build_fe_frame  # noqa: E402
from e87_badge.notify import NotifyBus, wait_for_frame, wait_for_raw  # noqa: E402

OUT = args.out
OUT.mkdir(parents=True, exist_ok=True)
result = {"started_utc": datetime.now(timezone.utc).isoformat(), "address": ADDRESS,
          "events": [], "services": [], "queries": []}


def event(kind, **values):
    row = {"time_utc": datetime.now(timezone.utc).isoformat(), "kind": kind, **values}
    result["events"].append(row)
    print(json.dumps(row), flush=True)


async def main():
    sightings = []

    def seen(device, adv):
        if device.address.upper() == ADDRESS:
            sightings.append({"name": adv.local_name, "rssi": adv.rssi,
                              "tx_power": adv.tx_power, "services": adv.service_uuids,
                              "manufacturer_data": {hex(k): v.hex() for k, v in adv.manufacturer_data.items()},
                              "service_data": {k: v.hex() for k, v in adv.service_data.items()},
                              "details": device.details})

    async with BleakScanner(detection_callback=seen) as scanner:
        await asyncio.sleep(8)
        device = next((d for d in scanner.discovered_devices if d.address.upper() == ADDRESS), None)
    result["advertisements"] = sightings
    if device is None:
        raise RuntimeError("Target badge did not advertise; no connection attempted")
    bus = NotifyBus()
    buffers = {}

    def notify(char, data):
        raw = bytes(data)
        event("notification", uuid=char.uuid, handle=char.handle, hex=raw.hex())
        # RCSP replies may span notifications. Keep buffers separate per characteristic.
        pending = buffers.get(char.uuid, b"") + raw
        if pending.startswith(b"\xfe\xdc\xba"):
            while len(pending) >= 7:
                size = int.from_bytes(pending[5:7], "big") + 8
                if len(pending) < size:
                    break
                bus.push(pending[:size])
                pending = pending[size:]
            buffers[char.uuid] = pending
        else:
            bus.push(raw)

    async with BleakClient(device, timeout=20) as client:
        event("connected")
        for service in client.services:
            sr = {"uuid": service.uuid, "handle": service.handle, "characteristics": []}
            result["services"].append(sr)
            for char in service.characteristics:
                cr = {"uuid": char.uuid, "handle": char.handle, "properties": char.properties,
                      "max_write_without_response_size": char.max_write_without_response_size,
                      "descriptors": []}
                sr["characteristics"].append(cr)
                if "read" in char.properties:
                    try:
                        raw = bytes(await asyncio.wait_for(client.read_gatt_char(char), 5))
                        cr["read_hex"] = raw.hex()
                        event("read", uuid=char.uuid, hex=raw.hex())
                    except Exception as exc:
                        cr["read_error"] = str(exc)
                for desc in char.descriptors:
                    dr = {"uuid": desc.uuid, "handle": desc.handle}
                    cr["descriptors"].append(dr)
                    try:
                        dr["read_hex"] = bytes(await asyncio.wait_for(client.read_gatt_descriptor(desc.handle), 5)).hex()
                    except Exception as exc:
                        dr["read_error"] = str(exc)
        for uuid in ALL_NOTIFY_UUIDS:
            await client.start_notify(uuid, notify)

        async def write(data):
            event("write", uuid=AE_WRITE_UUID, hex=data.hex())
            await client.write_gatt_char(AE_WRITE_UUID, data, response=False)

        await do_auth(write, bus)
        event("authenticated")
        # Qix REQ_BADGE_INFO, flags=0, selector 1 (screen geometry/memory).
        screen_request = bytes.fromhex("9ec800c6010001")
        event("write", uuid=FD_WRITE_UUID, hex=screen_request.hex())
        await client.write_gatt_char(FD_WRITE_UUID, screen_request, response=False)
        try:
            raw = await wait_for_raw(bus, lambda r: len(r) >= 6 and r[0] == 0x9e and r[3] == 0xc7,
                                     timeout=8, label="Qix badge info C7")
            result["qix_badge_info_hex"] = raw.hex()
            event("qix_badge_info", hex=raw.hex())
        except TimeoutError as exc:
            result["qix_badge_info_error"] = str(exc)
            event("qix_badge_info_timeout", error=str(exc))
        # Documented COMMAND_REQ_DATA with the battery selector 0x80.
        battery_request = bytes.fromhex("9eaa0029010080")
        event("write", uuid=FD_WRITE_UUID, hex=battery_request.hex())
        await client.write_gatt_char(FD_WRITE_UUID, battery_request, response=False)
        try:
            raw = await wait_for_raw(bus, lambda r: len(r) >= 8 and r[0] == 0x9e and r[3] == 0x27,
                                     timeout=8, label="Qix battery data")
            result["qix_battery_hex"] = raw.hex()
            event("qix_battery", hex=raw.hex())
        except TimeoutError as exc:
            result["qix_battery_error"] = str(exc)
            event("qix_battery_timeout", error=str(exc))
        for seq, (name, cmd, params) in enumerate([
            ("target_info_all", 0x03, bytes.fromhex("ffffffff00")),
            ("sys_info_public_all", 0x07, bytes.fromhex("ffffffffff")),
        ], start=1):
            qr = {"name": name, "command": cmd, "sequence": seq, "params_hex": params.hex()}
            result["queries"].append(qr)
            await write(build_fe_frame(0xC0, cmd, bytes([seq]) + params))
            try:
                frame = await wait_for_frame(bus, lambda f: f.cmd == cmd and f.flag == 0 and len(f.body) >= 2 and f.body[1] == seq,
                                             timeout=12, label=name)
                qr.update(status=frame.body[0], body_hex=frame.body.hex())
                event("query_result", **qr)
            except TimeoutError as exc:
                qr["error"] = str(exc)
                event("query_timeout", **qr)
        await asyncio.sleep(5)
        event("disconnecting", connected=client.is_connected)
    event("disconnected")


if __name__ == "__main__":
    try:
        asyncio.run(asyncio.wait_for(main(), 100))
    except Exception as exc:
        event("error", error=repr(exc))
        raise
    finally:
        result["finished_utc"] = datetime.now(timezone.utc).isoformat()
        (OUT / "ble-inventory.json").write_text(json.dumps(result, indent=2, default=str) + "\n")
