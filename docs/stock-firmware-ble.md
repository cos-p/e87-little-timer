# Talking to the stock firmware over BLE

Before any custom firmware, the badge was driven from Linux and Python through its original ZRun-compatible firmware. This page records that work, 13 November 2026. None of it applies to Little Timer, which turns BLE off during normal use.

Client: [jumpingmushroom/e87_badge](https://github.com/jumpingmushroom/e87_badge). Its highest published tag at inspection was `v0.1.14`, commit `50cc4a60f7d5527c393702fd8115f397122851f7`. It ran on Python 3.14 with our local transfer fix (below).

## Client findings

From the pinned Python source:

- `discovery.py` matches the exact name `E87` or advertised service `0000ae00-0000-1000-8000-00805f9b34fb`. A negative result does not exclude another ZRun variant.
- `const.py` also documents advertised service `0000fd00-0000-1000-8000-00805f9b34fb` and manufacturer identifier `0x6db3`. These are candidate fingerprints, not definitive hardware identification.
- Upload channel: service AE00, write characteristic AE01, notification characteristic AE02, all with the standard Bluetooth base UUID.
- Side channel: service `c2e6fd00-e966-1000-8000-bef9c223df6a`, write FD02 and notifications FD01/FD03/FD05 in the same UUID family.
- Static media is encoded as a 368×368 JPEG. This is an upload format, not the physical panel resolution. The badge reports 360×360 (see [hardware.md](hardware.md#3-screen-and-storage-information)). Animated media uses MJPEG AVI.
- `e87 info --address ...` connects, subscribes and authenticates. It does not parse hardware or firmware information. It writes authentication packets, so it is not a passive identification command.
- Upload commands pick the first matching device when `--address` is absent. Always pass an explicitly identified address.
- The supported media commands do not establish control of every setting, lighting feature or storage function.

## Example commands

```bash
e87 discover
e87 info --address AA:BB:CC:DD:EE:01
e87 text "Hello" --size 96 --colour white \
    --font /usr/share/fonts/liberation/LiberationSans-Regular.ttf \
    --address AA:BB:CC:DD:EE:01
```

The address is a placeholder. Keep the badge awake and in Bluetooth mode, and turn off phone Bluetooth while testing if the phone is holding the connection. An explicit font is passed because the client's default font search did not find the host's Liberation fonts. Its fallback produced very small text whatever size was requested.

A passive advertisement scanner and the other probe scripts are in [tools/](../tools/README.md).

## Local transfer fix

The first physical upload ([first-upload.log](../evidence/early-ble/first-upload.log)) failed. The badge asked for offset 490 through the end of a 1474-byte JPEG, then asked for the missing first 490 bytes. Upstream marked the whole file as sent once the highest offset had been reached, ignored the request for the missing prefix and timed out. Only 984 bytes were sent.

The fix honours each requested window, even after the end of the file has been reached. Each identical `(offset, window size)` request may be repeated up to eight times. After that, the client sends an abort and raises an error. The limit of eight is our own choice, not a documented device requirement.

- [patches/e87_badge/0001-honor-requested-windows.patch](../patches/e87_badge/0001-honor-requested-windows.patch): apply to the pinned client with `git apply`.
- [patches/e87_badge/test_window_requests.py](../patches/e87_badge/test_window_requests.py): copy into the client's `tests/` directory. It covers the real tail-before-prefix request, retransmission after a full send, and the abort for a repeatedly requested window.

Upstream tests gave 52 passed and 3 hardware tests skipped (`E87_BADGE_MAC` unset). With the fix, 55 passed and 3 were skipped. The original suite had not caught the physical failure. The fix has not been submitted upstream.

## What was verified

- A broad scan found one candidate: name `E87`, RSSI -72 dBm, advertised FD00 service, manufacturer `0x6db3`, payload `aabbccddee011606` (the badge address followed by `16 06`).
- GATT enumeration succeeded: AE00 upload service, vendor FD00 service, standard battery and GAP services. Full UUIDs and properties: [gatt-services.json](../evidence/early-ble/gatt-services.json).
- `e87 info` authenticated on the first attempt. This confirms the client's authentication protocol works with the badge. It does not identify the chip.
- The first retry after patching could not find the badge. The upstream fallback then raised `'str' object has no attribute 'details'` in the connection path ([hello-upload-fixed.log](../evidence/early-ble/hello-upload-fixed.log)). No upload happened.
- After the badge was put back into pairing mode, the patched client uploaded white "Hello" text, Liberation Sans size 96 ([hello-upload-restarted.log](../evidence/early-ble/hello-upload-restarted.log)). All 5229 JPEG bytes were sent, including the prefix requested after the tail. The badge returned FILE_COMPLETE (`0x20`), then SESSION_CLOSE (`0x1c`) with status `0x00`. The text displayed correctly, white on black. This verified the whole Python → BLE → display path.
- Persistent session ([tools/test_persistent_session.py](../tools/test_persistent_session.py), [persistent-session.log](../evidence/early-ble/persistent-session.log)): LINK 1 uploaded, the same connection stayed open through 60 seconds idle, and LINK 2 uploaded with close status `0x00`. The script then disconnected on purpose. A button press is therefore not needed for every upload while the connection stays open. LINK 2 was not visually confirmed, and reconnect behaviour after a drop was not investigated.

Animation, colour images, settings, lighting and storage management were never tested, because the project moved on to custom firmware. The hardware identification that followed is in [hardware.md](hardware.md).
