#!/usr/bin/env python3
"""Upload one Little Timer .ufw image to an E87 badge over BLE (Qix OTA).

Bounded, single-attempt uploader. On the same BLE link it authenticates,
checks the ATT MTU, the screen identity and the battery level, runs the qix_ble
bootstrap and then performs one firmware transfer. It never retries a transfer,
reconnects, resumes or resets the badge automatically.

The badge must already be in Update mode (advertising). Before any update
command is sent, an exclusive transfer-started marker is written to the log
directory. If the transfer does not finish with final status 0, the marker is
left in place and blocks further uploads to that address until a person has
inspected the evidence and deleted it.
"""
import argparse
import hashlib
import json
import logging
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_IMAGE = ROOT / 'timer/build/little-timer-reference-CANDIDATE.ufw'
DEFAULT_LOG_DIR = ROOT / 'timer/build/ota-logs'
MAC = re.compile(r'^([0-9A-F]{2}:){5}[0-9A-F]{2}$')
# 360x360 round panel, as reported by Qix REQ_BADGE_INFO selector 1 (0xC6 -> 0xC7).
EXPECTED_SCREEN = bytes.fromhex('016801680170017001')
MIN_BATTERY = 30


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--address', default=os.environ.get('E87_ADDRESS'),
                        help='badge Bluetooth address, e.g. AA:BB:CC:DD:EE:FF (or set E87_ADDRESS)')
    parser.add_argument('--image', type=Path, default=DEFAULT_IMAGE,
                        help='firmware image to send (default: %(default)s)')
    parser.add_argument('--sha256', help='refuse to upload unless the image has this SHA-256')
    parser.add_argument('--log-dir', type=Path, default=DEFAULT_LOG_DIR,
                        help='where logs, results and the transfer marker go (default: %(default)s)')
    parser.add_argument('--yes', action='store_true',
                        help='skip the interactive confirmation before connecting')
    args = parser.parse_args()
    if not args.address:
        parser.error('a badge address is required: pass --address AA:BB:CC:DD:EE:FF or set E87_ADDRESS')
    args.address = args.address.strip().upper()
    if not MAC.match(args.address):
        parser.error(f'--address {args.address!r} is not a Bluetooth MAC address (AA:BB:CC:DD:EE:FF)')
    if args.sha256 and not re.fullmatch(r'[0-9a-fA-F]{64}', args.sha256):
        parser.error('--sha256 must be 64 hexadecimal characters')
    if not args.image.is_file():
        parser.error(f'image {args.image} not found; build it with timer/scripts/build_firmware.sh or pass --image')
    return args


def main():
    args = parse_args()
    # Imported after argument parsing so --help works without the BLE stack.
    from qix_ble.auth import AuthSession
    from qix_ble.bond import prepare_fresh_pairing
    from qix_ble.bootstrap import run_bootstrap
    from qix_ble.update_manager import QixUpdater, validate_qix_wrapper
    from transport_bounded import BoundedTransport

    # Deterministic connection behaviour: one connection attempt, no forced
    # bond removal, BR/EDR changes or alternative connect paths.
    for name in ('QIX_FORGET_BOND', 'QIX_BREDR_OFF', 'QIX_NO_PAIR', 'QIX_CONNECT_VIA_DBUS', 'QIX_CONNECT_BY_ADDR'):
        os.environ.pop(name, None)
    os.environ['QIX_CONNECT_ATTEMPTS'] = '1'
    os.environ['QIX_CONNECT_TIMEOUT'] = '35'

    address = args.address
    data = args.image.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    if args.sha256 and sha != args.sha256.lower():
        sys.exit(f'Image SHA-256 {sha} does not match --sha256 {args.sha256.lower()}; nothing sent.')
    validate_qix_wrapper(data)

    out = args.log_dir
    out.mkdir(parents=True, exist_ok=True)
    marker = out / f'transfer-started-{address.replace(":", "")}.json'
    if marker.exists():
        sys.exit(f'{marker} exists: a previous transfer to {address} was requested and did not '
                 'confirm success. Inspect its result/log files and the badge before deleting the '
                 'marker. Transfers are never retried automatically.')

    print(f'Badge:  {address}\nImage:  {args.image} ({len(data)} bytes)\nSHA256: {sha}', flush=True)
    if not args.yes:
        answer = input('Flashing custom firmware can leave the badge unusable. Type "send" to continue: ')
        if answer.strip() != 'send':
            sys.exit('Not confirmed; nothing sent.')

    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s',
                        handlers=[logging.FileHandler(out / f'ota-{stamp}.log'), logging.StreamHandler()])
    record = {'time_utc': stamp, 'address': address, 'image': str(args.image),
              'image_sha256': sha, 'image_bytes': len(data),
              'transfer_requested': False, 'progress_percent': 0}
    result = out / f'result-{stamp}.json'

    def save():
        result.write_text(json.dumps(record, indent=2) + '\n')

    last = -1
    updater = None
    stop = lambda: None
    try:
        # Clear only this badge's pending host connection. No adapter reset,
        # cache deletion or bond removal.
        subprocess.run(['bluetoothctl', 'disconnect', address], timeout=10, check=False)
        stop = prepare_fresh_pairing(address)
        with BoundedTransport(address) as t:
            AuthSession(t, step_timeout=8).do_handshake()
            record['att_mtu'] = t.ensure_mtu()  # refuses below 247, before any update command
            logging.info('ATT MTU=%d; ordinary writes capped at min(MTU-3,512)', record['att_mtu'])
            screen = t.send_command(0xc6, b'\x01', expect_cmd=0xc7, timeout=8)
            assert screen.payload[:9] == EXPECTED_SCREEN, 'Unexpected screen identity'
            battery = t.send_command(0x29, b'\x80', expect_cmd=0x27, timeout=8)
            assert len(battery.payload) >= 2, 'Incomplete battery response'
            mode, percentage = battery.payload[:2]
            assert MIN_BATTERY <= percentage <= 100, f'Battery below {MIN_BATTERY}% or invalid; no flash'
            record.update(screen_payload_hex=screen.payload.hex(), battery_mode=mode, battery_percent=percentage)
            save()
            print(f'Preflight passed: {percentage}% battery, identity matched.', flush=True)
            record['bootstrap'] = run_bootstrap(t)
            save()
            t.drain()
            t.drain_ae02_raw()

            def progress(value):
                nonlocal last
                pct = int(value * 100)
                if pct != last:
                    last = pct
                    record['progress_percent'] = pct
                    save()
                    print(f'Upload {pct}%', flush=True)

            updater = QixUpdater(t)
            record['transfer_requested'] = True
            # Exclusive create: refuses if another run raced us to the marker.
            with marker.open('x') as f:
                f.write(json.dumps(record, indent=2) + '\n')
            save()
            updater.flash(data, on_progress=progress, timeout_per_chunk=30, timeout_req=30, timeout_final=30,
                          on_reconnect=None, max_reconnects=0)
            record.update(result='transfer_success', updater_state=updater.state.name, final_status=0,
                          completed_at_utc=datetime.now(timezone.utc).isoformat(), hardware_boot_confirmed=False)
            save()
            # Final status 0 is a confirmed outcome, so release the per-badge lock.
            marker.rename(out / f'transfer-completed-{address.replace(":", "")}-{stamp}.json')
            print('TRANSFER SUCCESS: final status 0. Check that the badge reboots into the new firmware.',
                  flush=True)
    except BaseException as e:
        record.update(result='stopped', error=repr(e), updater_state=updater.state.name if updater else None)
        save()
        raise
    finally:
        stop()


if __name__ == '__main__':
    main()
