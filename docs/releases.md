# Firmware releases

Every Little Timer image sent to a badge, with the SHA-256 of the raw application (`app.bin`) and of the `.ufw` update container sent over Bluetooth. All dates are in 2026. "Boot confirmed" means someone looked at the badge after the transfer and saw the new image running. The transfer itself counted as complete when the uploader reached 100% and the badge returned final Qix status 0.

**No binaries are distributed.** Every image links the JieLi SDK's proprietary libraries, and the SDK has no published licence (see [THIRD_PARTY.md](../THIRD_PARTY.md)). Build your own with [timer/scripts/build_firmware.sh](../timer/scripts/build_firmware.sh) and compare it with the hashes below.

## Installed versions

| Version | Date | Badge | Change summary | `app.bin` SHA-256 | `.ufw` SHA-256 |
| --- | --- | --- | --- | --- | --- |
| v1 | 13 Nov | 1 | First timer: five presets, clockwise ring, touch Start/Pause, visual-only finish. Grown-ups was reached by holding the title for 3 s, and that hold never worked on the device, which left no way back to Bluetooth update mode. Boot confirmed. | `665badb8572416f1d48524bb378dc036dcd74aa5d481a4331c90a3b6620f2db6` | `ede39b3a5bf4eb1ab1895be20bf71a2dc994f011481550c8a46b4297695b811c` |
| v3 | 13 Nov | 1 | Recovery release: top button turns the screen off and on, both buttons held 3 s open Update, a 500 ms full-screen colour alert on finish, confirmation taps to cancel, and fixes to the transfer lock and charge-key handling. The screen was blank after the first boot. It worked after a battery power cycle, then became very slow after charging overnight. | `52ac3c5e94eb19e32fa5bc5e286392ba90f905e4f27e3816d12c3d913b097471` | `2eefc382cbbec744121bf38e173b69e91eed5717fa5755a74e2247f241d6865f` |
| diag-v5 | 15 Nov | 1 | v5 plus an on-screen lag readout. v5 bounded the display-TE timing calibration, cached backlight writes, and added Grown-ups → Restart and an independent restart task (top button held 10 s). The first upload attempt stopped at 7%. A vendor RCSP reboot recovered the badge and a retry with a bounded-write transport succeeded. Boot confirmed. | `8324b045e6c9e73912ad0794b5c6ba41a2f718c58bd16937d268f317c8a8a04f` | `b4c8935f2ceb12b2cb0c424521df5fbb23d5b6bc995d0ad4931cfa35a3980415` |
| diag-v5-sound | 15 Nov | 1 | First piezo beeper on the SPK pads. Audible, but very quiet with a loose disc. | `a862839a8d62e332f48982d60c9cc77a19ab4747bdb5da8e5c34124e32b33070` | `dbff8be18d39de9b3e830e5d18447cb3553c1cfe5c7ad30d28b6f9736c102896` |
| diag-v5-pitch | 15 Nov | 1 | Beeper pitch test (tone generated on the fly). 3500 to 3750 Hz was loudest. This transfer took about 29 minutes at ATT MTU 23, so later uploaders refuse to start below MTU 247. | `06e216c286393c6657a7f573d55a9c9603722d94914727443f1b3cc2dca69f19` | `59c20e13d836131ef64f1fd70f1a7ed37e122df5491ae080aaae7feaca602765` |
| v6 | 15 Nov | 1 | Hidden Grown-ups entry (both buttons 3 s, then tap the screen edges top, right, bottom, left). Both buttons held 10 s open Update directly. Grown-ups menu with battery and version, Update, Sound, Debug and Restart. 3.6 kHz alert, Sound loud/quiet/off. The screen sleeps when idle. Boot confirmed. | `2b0920aca0217b35b24a08855e8ae75132b22f1e255709ed2e62e54d6798e885` | `d0e0fa887bdcc7070e533d9fbdb1413bd7fff63a36c6bac665deec00641c3c92` |
| v7 | 15 Nov | 1 | UI pass: Stop button and a separate "Stop the timer?" screen, Done / "N min again" on finish, play/pause/stop pictures on buttons, larger touch areas, quieter "quiet". Boot confirmed. | `91395d46b9583e7edac618a691a5feffc7060bba6f3d41e97a515930cb9deee2` | `337192dcd5d3055edc616137d5609988aa4b3ee76dbf59c747f6174b69b4e16b` |
| v8 | 16 Nov (badge 1), 23 Nov (badge 2) | 1, 2 | All child-facing screens in Romanian, with a generated Montserrat font for ă â î ș ț. A UI watchdog restarts the badge if the UI loop stalls for about 6 s. Debug gains display-path counters. Badge 2 was flashed from stock firmware, and boot was confirmed there. | `5d1757b3741e5be276a2468c2a8465909bb9ab17c88c19ee8c85300da07eadb5` | `8624963facd1e5068bfa5b962cb6debd5419724db341188db1b032f80f453887` |
| **v9** | 23 Nov | 2 | Taps register first time: buttons and tiles react to LVGL `CLICKED` instead of `SHORT_CLICKED`, which was dropped when a press lasted past 400 ms. Bigger Start and Back buttons on the Ready screen. **Current release.** | `243683f3227079750ac09334df66dc8f2e70fe12ab605fb1a4a4ef29cbd05a7b` | `5a7c6f1225199905021a36f4997b088abfff8d9acdd1ea8f69a0e1fffa517aea` |

Badge 1 was retired after the +BAT pad repair described in [hardware.md](hardware.md#lifted-bat-pad-badge-1). Badge 2 went straight from stock firmware to v8 and then v9.

## Built but never uploaded

| Version | What it was | `app.bin` SHA-256 | `.ufw` SHA-256 |
| --- | --- | --- | --- |
| v2 | First recovery candidate. Review findings were fixed in v3. | `e75f180a8c14d6c0e091f6be391c7ca2b44581c23189899f3afe6db7c51fe7f2` | `e046a99cb69a396cd32f2e0cac6f0a252898a840f6a4919f1da357d048823dcf` |
| v4 | TE timing bound, restart task, Grown-ups → Restart. Superseded by v5 after review. | `1ede076eebca689141d1706aa9fc137310288cb466d3f3243bb46c95efac2978` | `31f13c6ac7f5338837fbac23be874b3844eb2e43fe518d0ecf7a5ef88055dc05` |
| v5 | v4 with a qualified-release check before the 10 s restart hold and no logging in the recovery task. It went out only as diag-v5. | `462dd381f39a7f959c7817ecd05b63a419fc0b6b5236564ab0095658a67c44da` | `9f1945256813f2e02104a377cc80e36e716868cc062e36f5f2980bce2d1f296b` |
| v8a | The first Romanian build, without the watchdog. Replaced by v8 before upload. | `156899e9eb79bb53d90f56a498cbb3b4d6d4ba21e2aa4ccc40b890fcc680dab6` | `7f950f0d46035efdc20227f45ed81efed1e3afbc0d8612fb9193527610ea7f61` |

## Reproducing v9

The sources in this repository are the v9 sources (`LT_VERSION "v9"` in [little_timer_ui.h](../timer/firmware/little_timer_ui.h)). `timer/scripts/setup.sh` pins the SDK, research repository and compiler. Running `timer/scripts/build_firmware.sh` then gives an `app.bin` of 977,536 bytes (18,080 bytes of headroom in the 995,616-byte slot).

The build is **not bit-for-bit reproducible**, because the SDK embeds the compiler's `__DATE__` and `__TIME__` strings. A rebuild on 7 December 2026 differed from the v9 `app.bin` in exactly 9 bytes, all inside those two strings (`Nov 23 2026` / `16:41:10` in v9). Because of that difference, the `.ufw` container checksums and both SHA-256 hashes differ too. To check a build against v9, compare `app.bin` with those strings masked, or check that `cmp -l` lists only differences inside the date and time strings.
