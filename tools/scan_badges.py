"""Scan advertisements only; matches are candidates, not verified hardware."""

import argparse
import asyncio
import json

from bleak import BleakScanner


async def main(seconds: float, show_all: bool) -> None:
    devices = await BleakScanner.discover(timeout=seconds, return_adv=True)
    candidates = []
    for device, adv in devices.values():
        name = adv.local_name or device.name or ""
        uuids = {value.lower() for value in adv.service_uuids}
        reasons = []
        if any(token in name.upper() for token in ("E87", "L8", "DG01", "ZRUN")):
            reasons.append("name")
        if uuids & {
            "0000ae00-0000-1000-8000-00805f9b34fb",
            "0000fd00-0000-1000-8000-00805f9b34fb",
            "c2e6fd00-e966-1000-8000-bef9c223df6a",
        }:
            reasons.append("service UUID")
        if 0x6DB3 in adv.manufacturer_data:
            reasons.append("manufacturer identifier")
        if reasons or show_all:
            candidates.append({
                "address": device.address,
                "name": name,
                "rssi": adv.rssi,
                "service_uuids": sorted(uuids),
                "manufacturer_data": {
                    f"0x{key:04x}": value.hex()
                    for key, value in adv.manufacturer_data.items()
                },
                "candidate_reasons": reasons,
            })
    print(json.dumps({"devices_seen": len(devices), "results": candidates}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=15)
    parser.add_argument("--all", action="store_true", help="Include unmatched devices")
    args = parser.parse_args()
    if not 0 < args.seconds <= 60:
        parser.error("--seconds must be greater than zero and at most 60")
    asyncio.run(main(args.seconds, args.all))
