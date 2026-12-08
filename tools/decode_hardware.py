"""Decode the saved hardware probe offline, preserving raw field values.

RCSP identity semantics follow JieLi's official SDK 2.2.0, not the community
decoder's conflicting VID and firmware interpretations. See docs/hardware.md.

Reads ble-inventory.json and writes decoded.json in evidence/hardware/ (or the
directory given with --dir). No Bluetooth access.
"""
import argparse
import json
from pathlib import Path
import struct

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--dir", type=Path, default=Path(__file__).resolve().parents[1] / "evidence" / "hardware",
                    help="directory holding ble-inventory.json (default: %(default)s)")
ROOT = parser.parse_args().dir
data = json.loads((ROOT / "ble-inventory.json").read_text())


def tlvs(raw):
    result = []
    pos = 0
    while pos < len(raw):
        length = raw[pos]
        if length < 1 or pos + 1 + length > len(raw):
            raise ValueError(f"Invalid TLV at {pos}")
        value = raw[pos + 2:pos + 1 + length]
        result.append({"type": raw[pos + 1], "hex": value.hex(), "length": len(value)})
        pos += length + 1
    return result


def qix(raw_hex, command):
    raw = bytes.fromhex(raw_hex)
    assert raw[0] == 0x9e and raw[3] == command
    assert len(raw) == 6 + int.from_bytes(raw[4:6], "little")
    assert raw[1] == sum(raw[2:]) & 255
    return raw[6:]


def version(raw):
    n = int.from_bytes(raw, "big")
    return "V_" + ".".join(str((n >> shift) & 15) for shift in (12, 8, 4, 0))


queries = {q["name"]: q for q in data["queries"]}
target_body = bytes.fromhex(queries["target_info_all"]["body_hex"])
system_body = bytes.fromhex(queries["sys_info_public_all"]["body_hex"])
assert target_body[:2] == b"\x00\x01"
assert system_body[:3] == b"\x00\x02\xff"
target = tlvs(target_body[2:])
system = tlvs(system_body[3:])
attrs = {a["type"]: bytes.fromhex(a["hex"]) for a in target}
assert len(attrs[10]) == 4  # legacy UID/PID variant; vendor ID isn't in these bytes
screen = qix(data["qix_badge_info_hex"], 0xc7)
assert len(screen) == 13 and screen[0] == 1
width, height, image_width, image_height, memory = struct.unpack("<HHHHI", screen[1:])
decoded = {
    "source": "ble-inventory.json",
    "target_tlvs": target,
    "system_tlvs": system,
    "identity": {
        "protocol_version": f"V{attrs[0][0] >> 4}.{attrs[0][0] & 15}",
        "firmware_version_field": version(attrs[5]),
        "bootloader_version_field": version(attrs[7]),
        "sdk_type": attrs[6][0],
        "sdk_type_name": "JL_CHIP_FLAG_707N_WATCH" if attrs[6] == b"\x0d" else "unmapped",
        "uid": int.from_bytes(attrs[10][:2], "big"),
        "pid": int.from_bytes(attrs[10][2:], "big"),
        "sdk_default_vid_not_transmitted": 0x05d6,
        "project_code": attrs[12].decode(),
        "rcsp_send_mtu": int.from_bytes(attrs[13][:2], "big"),
        "rcsp_receive_mtu": int.from_bytes(attrs[13][2:], "big"),
    },
    "screen": {"width": width, "height": height,
               "picture_width": image_width, "picture_height": image_height,
               "memory_raw": memory, "memory_units": "not established by wire format"},
}
if "qix_battery_hex" in data:
    battery = qix(data["qix_battery_hex"], 0x27)
    assert len(battery) == 2 and battery[1] <= 100
    decoded["battery"] = {"mode_raw": battery[0], "reported_percent": battery[1]}
(ROOT / "decoded.json").write_text(json.dumps(decoded, indent=2) + "\n")
print(json.dumps({k: v for k, v in decoded.items() if k not in ("target_tlvs", "system_tlvs")}, indent=2))
