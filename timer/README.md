# Little Timer

Custom firmware for the E87 round badge: a countdown timer for a young child, with Romanian on-screen text. This page describes **v9**, the current release. Version history and hashes are in [docs/releases.md](../docs/releases.md).

```
timer/
  core/        portable C timer model (no allocation, no I/O), shared by firmware and preview
  firmware/    LVGL UI and SDK overlay: little_timer_ui.h plus .inc modules, Romanian font
  preview/     browser preview (HTML/JS + the core compiled to WebAssembly)
  scripts/     setup, firmware build, overlay, manifest and font-generation scripts
  tests/       native and WebAssembly tests of the core; integration tests against the SDK
```

## Using the timer (v9)

**Child screens (touch):**

1. **Alege timpul** ("pick the time"): five tiles arranged clockwise from the top: **1, 2, 5, 10, 20 min**. Each has its own colour and picture (sun, sprout, fish, moon, star).
2. **Ești gata?** ("ready?"): the background takes the tile's colour. **Pornește** starts the countdown and **Înapoi** goes back.
3. **Timpul trece** ("time is passing"): remaining time as `m:ss` and a coloured ring whose empty part grows clockwise from twelve o'clock. **Pauză** pauses (the screen then reads **Facem o pauză** and the button becomes **Continuă**). **Oprește** opens **Oprim acum?** ("stop now?"): **Continuăm** returns to the countdown and **Oprim** cancels it. The countdown keeps running underneath, and the question closes itself after 6 s without an answer.
4. **Gata! Bravo!**: the screen wakes, the background cycles through five colours every 500 ms, and the piezo (if fitted) beeps for 30 s. After that the colour alert continues silently. **Am terminat** returns to the start, and **Încă N min** goes straight back to Ready with the same time.

Buttons and tiles react on release (LVGL `CLICKED`), and each has 6 px of extra touch margin.

**Physical buttons:**

| Button | Action |
| --- | --- |
| Top, short press | Screen off/on (backlight and touch). The countdown continues; the CPU and panel stay running. Turning the screen off also silences a finished alert. |
| Bottom, short press | Before starting: step to the next duration (shown on the Ready screen; starting is touch-only). While timing: pause/resume. On the finished screen: acknowledge. On a dark screen: wake only. |
| Bottom, hold 2 s | Cancel a running or paused timer |
| Both, hold 3 s | Open the Grown-ups lock screen |
| Both, hold 10 s | Open Bluetooth Update directly (a touch-free route, in case the touchscreen fails) |
| Top, hold 10 s | Restart, handled by a separate recovery task so that it works even if the UI is stuck. Blocked during an update. |

**Grown-ups** is deliberately hidden from the child. Hold both buttons for 3 s and **Doar pentru adulți** ("adults only") appears with four dots. Then tap the screen edge **top, right, bottom, left**. A wrong tap, a tap in the middle, the bottom button, or 15 s without the next correct tap closes it. The Grown-ups menu (in English) shows battery % and version, and offers:

- **Update**: enables BLE and waits for an uploader ("UPDATE MODE / Waiting for connection"). While a host is connected, or once staging has started, the controls are locked until reboot. A running timer is paused on entry. The upstream low-battery gate applies.
- **Sound**: loud → quiet → off (loud again at every boot). Choosing loud or quiet plays one sample. The tone is 3.6 kHz, and quiet is about −11 dB.
- **Debug**: an on-screen readout of UI-loop, render, flush and display-TE timings, heap and battery, for diagnosing lag from a photo. Off at every boot.
- **Restart**: tap twice within 3 s.
- **Back**. The menu also closes itself after 60 s untouched.

**Power and other behaviour:**

- Brightness is 30% (10% while charging). The screen sleeps after 2 min untouched on the pick and ready screens, and after 10 min on the paused and finished screens. A sleep on the finished screen also ends the alert. It never sleeps while a countdown runs. Either button wakes it.
- While charging, the vendor charging screen (**SE ÎNCARCĂ** / **ÎNCĂRCAT**) takes over the display. The timer keeps counting and reappears on unplug. Expiry wakes the display.
- BLE is off except in Update. The reference firmware's scanner and other tool menus are not built.
- A UI watchdog in the recovery task restarts the badge if the UI loop has not advanced for about 6 s, except during an update or connection. This was added for a rare multi-minute stall inside `lv_timer_handler()` that appeared after 2 to 3 hours of uptime. Its root cause is still unknown.
- A reboot returns to the pick screen. Nothing is written to flash, and there is no software power-off: the reference firmware documents a wake failure after soft power-off.
- Sound needs a piezo on the SPK pads (see [docs/hardware.md](../docs/hardware.md#piezo-buzzer-on-the-spk-pads)). Without one, the alert is visual only.

## Browser preview

```bash
make -C timer all     # native tests, then build preview/timer.wasm
make -C timer serve   # http://127.0.0.1:8765
```

The preview runs the real C timing model compiled to WebAssembly, with an HTML/SVG approximation of the screen and a speed control. **It lags the firmware.** It still shows the earlier English UI ("Pick your time") with the version-1 controls: no Stop confirmation screen, no Grown-ups, no sleep, no sound. Use it to try the timing model and layout.

`make all` needs a wasm32-capable `clang` and `wasm-ld`. `setup.sh` (below) extracts an `lld` package locally for this. On other hosts, pass `WASM_LD=/path/to/wasm-ld` (and `CLANG=...` if needed).

## Building the firmware

```bash
bash timer/scripts/setup.sh                  # or --firmware-only to skip the preview linker
bash timer/scripts/build_firmware.sh
```

Nothing is installed system-wide and nothing is sent to a badge. `setup.sh` fetches and pins:

| Input | Pin |
| --- | --- |
| [ElectronicCats/jieli-ble-badge-research](https://github.com/ElectronicCats/jieli-ble-badge-research) | commit `1802a8860d87f02c4c8562721f49ee85f1031dce`, cloned into `vendor/` |
| JieLi SDK `e_badge_707_sdk_200` (submodule of the above) | commit `d0167685d032d745d88fe50233302edd46941622`; the research repository's `setup-badge-build.sh` then applies its badge patch |
| JieLi pi32v2 compiler (`linux-toolchain`, 20260730.1, clang 4.0.1) | SHA-256 `a1545cddbc451a06bac43eb5cd96d831470c42a97c5c0b1f98879a20fc7647bd` |
| `lld` 23.1.5 package for the preview's `wasm-ld` (Arch; uses the host's libLLVM) | SHA-256 `48f8e5b8c14b30bfb8a22a67303b1fa4204535f0793a386432a57227d3d2ecb2` |

JieLi's compiler URL is a rolling endpoint. `setup.sh` fails if the bytes change instead of silently accepting a new compiler, so the download may stop working. A cached archive in `timer/build/` keeps working.

`build_firmware.sh`:

1. Runs the native core tests.
2. Applies our overlay with [apply_firmware.py](scripts/apply_firmware.py). It first checks the SHA-256 of each upstream-patched SDK file it touches and refuses to continue on a mismatch. It then trims LVGL fonts to the characters actually used, with the research repository's `strip_lvgl_font.py`, so the application fits its slot.
3. Builds the SDK clean (`MENU=1 BOARD=e87`), because the SDK does not track configuration and header changes reliably.
4. Packs `app.bin` into the research repository's reference `custom-fw-ac707n.ufw` with its `swap_app.py`.
5. Runs [build_manifest.py](scripts/build_manifest.py). This enforces the **995,616-byte** application slot and checks the Qix wrapper, UFW header, file list and changed payload CRCs. It also confirms that the embedded application is ours and that the reference's protected bytes and layout are unchanged. Some inherited payload CRCs cannot be validated with the available parser. The manifest lists them.

Outputs in `timer/build/`:

| File | Purpose |
| --- | --- |
| `little-timer-reference-app.bin` | Raw application. **Not an OTA payload on its own.** |
| `little-timer-reference-CANDIDATE.ufw` | The update container that is sent to the badge |
| `candidate-manifest.json` | Hashes, source pins, sizes, packaging checks and what is *not* validated |
| `firmware-build.log`, `package.log` | Compiler and packager transcripts |

The build is not bit-for-bit reproducible because the SDK embeds `__DATE__`/`__TIME__`. A rebuild of these sources differs from the released v9 `app.bin` only in those strings. See [docs/releases.md](../docs/releases.md#reproducing-v9).

The image keeps the reference container's bootloader and configuration, and assumes the reference board's ST77916-class panel, AXS5106L touch, ADKEY wiring, flash layout and chipkey `0x9847`. The only compatibility evidence is that two E87 badges with the `QX7613_V1.3` board have booted it.

### Romanian font

LVGL's built-in fonts have no ă â î ș ț. [make_ro_font.py](scripts/make_ro_font.py) renders just those ten letters (comma-below ș/ț) from [fonts/Montserrat-Medium.ttf](firmware/fonts/Montserrat-Medium.ttf) into [lt_font_ro.inc](firmware/lt_font_ro.inc) at 14, 28 and 36 px. Each size falls back to LVGL's Montserrat at the same size. `--check` compares the rendered ASCII with LVGL's own 28 px glyphs. Montserrat is under the SIL Open Font License ([OFL.txt](firmware/fonts/OFL.txt)).

## Tests

```bash
make -C timer test test-wasm                      # core model, native and WebAssembly
python3 -m unittest discover -s timer/tests/integration
```

The core tests cover each duration, exact expiry, no premature zero, late callbacks, long pauses, invalid transitions, 32-bit millisecond rollover and the cancel hold. The clock contract is a monotonic 32-bit millisecond source, ticked at least once per wrap (about 49.7 days). There is no wall-clock or Bluetooth dependency.

The integration tests compile real pieces of the overlaid SDK on the host and simulate the hardware. They cover the ADC key reader, the lock-pattern zones, the update lock and transfer guards, display-TE timing bounds, and the recovery and restart task. They need the fetched SDK. None of these tests exercises the LCD, touch, battery, radio or countdown drift on real hardware.

## Flashing

Nothing in `timer/` talks to a badge. The uploader and its safety checks live in [tools/upload/](../tools/upload/), described in [tools/README.md](../tools/README.md). Read the brick-risk warning in the [top-level README](../README.md#flashing) first: the badge has no USB port, and no stock-firmware backup or verified recovery route exists.
