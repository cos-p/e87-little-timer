# Little Timer for the E87 round badge

<p>
  <img src="docs/images/timer-picker-in-hand.jpg" alt="Little Timer duration picker (Romanian UI) held in a hand" width="49%">
  <img src="docs/images/timer-running.jpg" alt="Little Timer counting down on the badge, Romanian UI" width="49%">
</p>

The "E87" is a round Bluetooth display badge sold on AliExpress for about £6. It has a 360×360 colour touchscreen, two side buttons and a rechargeable battery with magnetic charging contacts, and normally runs the ZRun phone app. Inside is a JieLi AC707N-family chip. This project replaces the stock firmware, over Bluetooth, with **Little Timer**: a standalone countdown timer for a young child. The child picks 1, 2, 5, 10 or 20 minutes, presses start, and watches a coloured ring empty clockwise. When time is up the screen flashes colours and, with an added piezo disc, beeps. The child-facing text is Romanian. Adult settings sit behind a hidden button-and-tap pattern.

The repository also documents the hardware investigation that came first. It covers identifying the chip and screen over BLE from the stock firmware, a teardown, the repair of a lifted battery pad, and a piezo buzzer wired to the chip's unused speaker pads.

## Status

- **v9** (23 November 2026) is the current firmware. It runs on the project's second badge, which went from stock firmware to v8 and then v9 entirely over Bluetooth.
- The first badge ran v1 to v8 and was retired after a battery-pad repair (see [docs/hardware.md](docs/hardware.md)).
- Full version history, change notes and SHA-256 hashes: [docs/releases.md](docs/releases.md).
- Known open issue: a rare UI stall of up to about 3 minutes inside LVGL's render loop, seen after 2 to 3 hours of uptime. Its cause is still unknown. Since v8, a watchdog restarts the badge if the UI loop stops advancing for about 6 s.

This is a hobby project, tested on two units of one board revision (`QX7613_V1.3`). Treat it as a worked example.

## Repository layout

| Path | Contents |
| --- | --- |
| [timer/](timer/README.md) | Little Timer: portable C core, LVGL firmware overlay, browser preview, build scripts and tests |
| [tools/](tools/README.md) | Host-side Python tools: BLE scanner, hardware probe and decoder, persistent-session test, and the firmware uploader ([tools/upload/](tools/upload/)) |
| [docs/hardware.md](docs/hardware.md) | Hardware investigation: chip family, screen, battery, GATT map, teardown, PCB labels, +BAT repair, piezo |
| [docs/stock-firmware-ble.md](docs/stock-firmware-ble.md) | Driving the stock firmware from Python, and the upload bug fixed along the way |
| [docs/releases.md](docs/releases.md) | Firmware versions and hashes |
| [docs/images/](docs/images/) | Photographs (EXIF stripped) |
| [evidence/](evidence/README.md) | Raw BLE captures and decoded identity data from the stock firmware |
| [patches/e87_badge/](patches/e87_badge/) | Fix and regression test for the upstream `e87_badge` client's upload windowing |

`vendor/` (upstream checkouts and the JieLi SDK) and `timer/build/` are created by the setup script and are not committed.

## Quick start

### Try the UI in a browser

```bash
make -C timer all     # native tests + WebAssembly build
make -C timer serve   # then open http://127.0.0.1:8765
```

The preview runs the real C timing model compiled to WebAssembly. It still shows the earlier English, version-1 interface. `make all` needs a wasm32-capable clang and `wasm-ld`. See [timer/README.md](timer/README.md#browser-preview).

### Build the firmware

```bash
bash timer/scripts/setup.sh          # fetch pinned research repo, JieLi SDK and compiler into vendor/ and timer/build/
bash timer/scripts/build_firmware.sh # test, overlay, cross-compile, package, check
```

The output is `timer/build/little-timer-reference-CANDIDATE.ufw` plus a manifest of what was and was not checked. The SDK download is large. Builds match the published hashes except for embedded build date and time strings. See [docs/releases.md](docs/releases.md#reproducing-v9).

### Flashing

> [!WARNING]
> **You can brick your badge.** The E87 has **no USB port**. The only route in is the Bluetooth update service, and Little Timer turns Bluetooth off except in its own hidden Update mode. A firmware that boots but cannot reach Update mode leaves you with no way back. This happened with v1 here: its only route to Update mode was a touchscreen hold that never worked on the device. **No stock-firmware backup was made, and restoring the stock firmware has never been tested.** The board has labelled DP/DM pads, but wired recovery through them has not been tried. The image assumes the reference board's display, touch, buttons, flash layout and chipkey. Two badges with that board booted it, and nothing more is known. Do not flash a badge you are not prepared to lose.

If you go ahead:

1. Build the image, and check its hash and manifest.
2. Charge the badge well, because the uploader refuses below 30%. Put it in update mode. On Little Timer, use Grown-ups → Update, or hold both buttons for 10 s (it then advertises as `EC-BADGE`). On stock firmware, the badge's normal Bluetooth pairing mode (advertising as `E87`) accepted the update, but this repository's uploader has only been used against Little Timer's Update mode. Both first flashes from stock used the ElectronicCats `qix-ble` updater directly.
3. Run the read-only preflight and then the uploader in [tools/upload/](tools/upload/) with the badge's address. See [tools/README.md](tools/README.md) for usage. The uploader makes one bounded attempt and never retries, resumes or resets on its own. It checks the screen identity, battery and ATT MTU before sending anything.
4. Wait for 100% and final status 0, then confirm the badge actually boots. A completed transfer alone does not prove that.

How to use the timer once it is installed (buttons, the Grown-ups pattern, sound, sleep) is described in [timer/README.md](timer/README.md#using-the-timer-v9).

## Hardware summary

| | |
| --- | --- |
| SoC | JieLi 707N watch family (RCSP chip flag `0x0D`). AC707N/BR35, pi32v2 core, per the reference |
| Board | `QX7613_V1.3_20250525`, labelled DP/DM/5V/GND/3V3/VBAT/SPK/MIC pads |
| Display | 360×360 round (firmware-reported). The reference uses an ST77916-class QSPI controller |
| Touch | AXS5106L (chip marking read on our board) |
| Battery | 3.7 V, 450 mAh lithium-polymer cell (label `602040`), soldered leads |
| Buttons | Two, read through one ADC input (ADKEY), as on the reference board |
| Sound | None fitted. A passive piezo across the `SPK+`/`-SPK` pads, with about 1 kΩ in series, works well |
| Radio | BLE. Stock GATT: AE00 upload service and vendor FD00 Qix service |
| Ports | No USB connector, two magnetic charging contacts |

Evidence, confidence levels and photographs: [docs/hardware.md](docs/hardware.md).

## Credits

- [jumpingmushroom/e87_badge](https://github.com/jumpingmushroom/e87_badge) (MIT): Python client for the stock firmware's BLE protocol. Our first uploads used it, with [a fix](patches/e87_badge/).
- [ElectronicCats/jieli-ble-badge-research](https://github.com/ElectronicCats/jieli-ble-badge-research) (MIT): reverse-engineering of this badge family. It provided the reference board patch, pinned JieLi SDK, `qix-ble` updater, update container and packaging tools that Little Timer is built on.
- [hybridherbst/web-bluetooth-e87](https://github.com/hybridherbst/web-bluetooth-e87): screen-info and battery query formats.
- [LVGL](https://lvgl.io) and the [Montserrat](https://github.com/JulietaUla/Montserrat) typeface.

Details and licences: [THIRD_PARTY.md](THIRD_PARTY.md).

## License

MIT for this project's code and documentation (see [LICENSE](LICENSE)). Third-party components keep their own licences. The Montserrat font file is under the SIL Open Font License ([timer/firmware/fonts/OFL.txt](timer/firmware/fonts/OFL.txt)). The JieLi SDK is **not** included and firmware binaries are **not** distributed, because they contain JieLi's proprietary libraries.
