# Host tools

Python scripts for talking to an E87 badge over Bluetooth Low Energy (BLE) from a Linux host with BlueZ. Most of them connect to real hardware. Read each script's docstring before running it.

Every tool that connects to a badge needs its address. Pass `--address AA:BB:CC:DD:EE:FF` or set `E87_ADDRESS`. The tools stop with an error if neither is given. Use `scan_badges.py` to find the address.

## Prerequisites

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Two clients are not on PyPI and are installed from source checkouts under `vendor/` (gitignored):

- **qix_ble** (Qix/RCSP client). Used by `upload/` and `timer/scripts/preflight_flash.py`. `timer/scripts/setup.sh` clones the pinned ElectronicCats `jieli-ble-badge-research` checkout into `vendor/`. Then install the client:

  ```bash
  bash timer/scripts/setup.sh
  .venv/bin/pip install -e vendor/jieli-ble-badge-research/tools/qix-ble
  ```

  Instead of installing it, you can put it on the path with `PYTHONPATH=vendor/jieli-ble-badge-research/tools/qix-ble`.

- **e87_badge** (client for the stock firmware). Used by `probe_hardware.py` and `test_persistent_session.py`. Apply the local window-request fix from `patches/e87_badge/` before installing:

  ```bash
  git clone https://github.com/jumpingmushroom/e87_badge vendor/e87_badge
  git -C vendor/e87_badge checkout 50cc4a60f7d5527c393702fd8115f397122851f7
  git -C vendor/e87_badge apply ../../patches/e87_badge/0001-honor-requested-windows.patch
  .venv/bin/pip install -e vendor/e87_badge
  ```

  `patches/e87_badge/test_window_requests.py` is a regression test for that patch. Copy it into `vendor/e87_badge/tests/` and run `pytest` there.

The BLE tools need access to the host's system D-Bus and a working Bluetooth adapter.

## Tools

| Tool | Firmware | Connects? | What it does |
|---|---|---|---|
| `scan_badges.py` | any | scan only | Lists advertising devices whose name, service UUIDs or manufacturer ID look like an E87. Matches are only candidates. |
| `probe_hardware.py` | stock | yes, read-only | Reads GATT services, authenticates over RCSP and sends GET queries (identity, screen, battery). It does not upload, change settings, pair or flash. Writes `ble-inventory.json` (default `evidence/hardware/`; use `--out` to keep a new capture separate). |
| `decode_hardware.py` | none | no | Decodes `ble-inventory.json` offline into `decoded.json` (default `evidence/hardware/`, or `--dir`). |
| `test_persistent_session.py` | stock | yes, uploads | Experiment: sends two text images over one BLE connection with a 60-second idle gap, and fails if the link drops. |
| `upload/upload.py` | Little Timer in Update mode (only firmware it was used with) | yes, **flashes** | Bounded single-attempt firmware upload (see below). |

`timer/scripts/preflight_flash.py` is a read-only check to run before flashing. It validates the image locally, then connects, authenticates and reads the screen identity and battery level. It sends no OTA command and writes `timer/build/preflight.json`.

## Firmware uploader (`upload/`)

`upload.py` sends one `.ufw` image using qix_ble's `QixUpdater`. `transport_bounded.py` changes only the host side. Each Qix frame goes out as ordinary ATT writes of at most MTU-3 bytes. Each frame write has a 30-second limit, and a fragment whose write is uncertain is never retried.

Safety behaviour:

- One connection attempt (`QIX_CONNECT_ATTEMPTS=1`, 35 s timeout). Variables that force bond removal, BR/EDR changes or other connect paths are cleared. Before connecting, it runs `bluetoothctl disconnect` for this address only. It never resets the adapter or deletes bonds or caches.
- The image must pass qix_ble's wrapper validation. Its SHA-256 is always computed and recorded. With `--sha256`, the upload is refused unless the hash matches.
- On the same link, before any update command:
  - RCSP authentication
  - ATT MTU must be at least 247 (refused rather than a very slow 20-byte transfer)
  - screen identity must be 360×360
  - battery must be between 30% and 100%
  - then the qix_ble bootstrap runs
- Before the transfer starts, it creates an exclusive marker, `transfer-started-<address>.json`. If the transfer does not end with final status 0, the marker remains and blocks any further upload to that badge. Inspect the logs and the badge, then delete the marker by hand.
- No automatic retry, reconnect, resume or reset. Request, chunk and final-status timeouts are 30 s.
- It asks you to type `send` before connecting, unless `--yes` is given.

Logs (`ota-<UTC>.log`), result records (`result-<UTC>.json`) and markers go to `timer/build/ota-logs/` (change with `--log-dir`). Final status 0 means the badge accepted the image. It does not confirm that the badge booted it, so check the badge itself.

## Examples

```bash
export PYTHONPATH=vendor/jieli-ble-badge-research/tools/qix-ble   # only if qix_ble is not pip-installed

.venv/bin/python tools/scan_badges.py --seconds 15
.venv/bin/python tools/probe_hardware.py --address AA:BB:CC:DD:EE:FF --out captures/probe
.venv/bin/python tools/decode_hardware.py --dir captures/probe
E87_ADDRESS=AA:BB:CC:DD:EE:FF .venv/bin/python tools/test_persistent_session.py

# Flashing: build, preflight, then upload the image you just built.
bash timer/scripts/build_firmware.sh
.venv/bin/python timer/scripts/preflight_flash.py --address AA:BB:CC:DD:EE:FF
.venv/bin/python tools/upload/upload.py --address AA:BB:CC:DD:EE:FF \
    --image timer/build/little-timer-reference-CANDIDATE.ufw \
    --sha256 "$(sha256sum timer/build/little-timer-reference-CANDIDATE.ufw | cut -d' ' -f1)"
```

Flashing custom firmware to these badges can leave them unusable, and no recovery route is verified. Read the project README before uploading.
