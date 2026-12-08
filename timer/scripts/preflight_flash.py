#!/usr/bin/env python3
"""Read-only E87 identity/battery check; does not enter OTA or TEST_MODE.

Validates the firmware image locally, then connects, authenticates and reads
the screen identity and battery level. Writes timer/build/preflight.json.
"""
import argparse
import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'timer/build'
MAC = re.compile(r'^([0-9A-F]{2}:){5}[0-9A-F]{2}$')

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--address', default=os.environ.get('E87_ADDRESS'),
                    help='badge Bluetooth address, e.g. AA:BB:CC:DD:EE:FF (or set E87_ADDRESS)')
parser.add_argument('--image', type=Path, default=ROOT / 'timer/build/little-timer-reference-CANDIDATE.ufw',
                    help='firmware image to validate (default: %(default)s)')
parser.add_argument('--sha256', help='fail unless the image has this SHA-256')
args = parser.parse_args()
if not args.address:
    parser.error('a badge address is required: pass --address AA:BB:CC:DD:EE:FF or set E87_ADDRESS')
ADDRESS = args.address.strip().upper()
if not MAC.match(ADDRESS):
    parser.error(f'--address {ADDRESS!r} is not a Bluetooth MAC address (AA:BB:CC:DD:EE:FF)')
if not args.image.is_file():
    parser.error(f'image {args.image} not found; build it with timer/scripts/build_firmware.sh or pass --image')

from qix_ble.transport import QixTransport  # noqa: E402  (after --help)
from qix_ble.auth import AuthSession  # noqa: E402
from qix_ble.update_manager import validate_qix_wrapper  # noqa: E402

data = args.image.read_bytes()
sha = hashlib.sha256(data).hexdigest()
if args.sha256:
    assert sha == args.sha256.lower(), 'Candidate differs from reviewed image'
validate_qix_wrapper(data)
report = {'time_utc': datetime.now(timezone.utc).isoformat(), 'address': ADDRESS,
          'image': str(args.image), 'image_sha256': sha, 'image_bytes': len(data)}
with QixTransport(ADDRESS) as transport:
    AuthSession(transport, step_timeout=8).do_handshake()
    screen = transport.send_command(0xc6, b'\x01', expect_cmd=0xc7, timeout=8)
    report['screen_payload_hex'] = screen.payload.hex()
    assert screen.payload[:9] == bytes.fromhex('016801680170017001'), 'Screen identity differs'
    battery = transport.send_command(0x29, b'\x80', expect_cmd=0x27, timeout=8)
    assert len(battery.payload) >= 2, 'Battery reply incomplete'
    mode, percentage = battery.payload[:2]
    assert 0 <= percentage <= 100, 'Invalid battery value'
    report.update(battery_mode=mode, battery_percent=percentage)
    print(json.dumps(report, indent=2), flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'preflight.json').write_text(json.dumps(report, indent=2) + '\n')
    assert percentage >= 30, 'Battery below upstream 30% minimum; do not flash'
print('Preflight passed; no OTA command sent. BLE disconnected.', flush=True)
