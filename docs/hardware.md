# Our E87: hardware investigation

This page is the evidence log for the badge's hardware, newest findings first. Sections 1 to 10 describe the original Bluetooth-only investigation of the stock firmware (13 November 2026). They record the evidence available then, so a statement there such as "not physically inspected" was true at the time. The later sections supersede them where they say so.

Two badges were used. Badge 1 is the one investigated below. It ran Little Timer v1 to v8 and was retired after the battery-pad repair described next. Badge 2, bought later, got a piezo buzzer before its first flash and runs v9. As far as the photographs show, both carry the same `QX7613_V1.3` board. Badge addresses are redacted to `AA:BB:CC:DD:EE:01` throughout.

## Piezo buzzer on the SPK pads

The stock board has no speaker, and the community reference firmware describes its board as having none too. The board does have labelled `SPK+` / `-SPK` pads, which are the chip's class-D audio output. A bare passive piezo disc wired across them, with about 1 kΩ in series, is audible when the firmware drives the DAC. The first beep came on 15 November 2026 from the diagnostic sound build. A pitch test then found 3500 to 3750 Hz loudest, and the firmware uses 3.6 kHz. The disc is noticeably louder when it is pressed against the housing than when it hangs loose.

| Photo | What it shows |
| --- | --- |
| [piezo-spk-wiring.jpg](images/piezo-spk-wiring.jpg) | Underside of the board: red and black leads soldered to the `SPK` pads, piezo disc below |
| [pcb-piezo-wiring.jpg](images/pcb-piezo-wiring.jpg) | Component side with the piezo leads. The series resistor sits in heat-shrink on one lead |
| [piezo-installed.jpg](images/piezo-installed.jpg) | Disc fixed to the inside of the rear shell |
| [final-assembly-inside.jpg](images/final-assembly-inside.jpg) | Everything back in place under the battery before closing |

Firmware side: [timer/firmware/timer_buzzer.inc](../timer/firmware/timer_buzzer.inc). A dedicated task generates the square wave and feeds it to the DAC, so a slow screen refresh cannot starve the audio buffer. The firmware plays no tone files from flash.

## Lifted +BAT pad (badge 1)

On 16 November 2026 the battery's positive lead pulled the `+BAT` pad off badge 1's board and took an L-shaped piece of the trace with it. The photographs record the diagnosis and the repair plan:

- [pcb-bat-pad-closeup.jpg](images/pcb-bat-pad-closeup.jpg): the board near the `+BAT` label, with the battery leads.
- [repair-bat-pad-annotated.jpg](images/repair-bat-pad-annotated.jpg): the missing pad, the battery-negative contact (which must not show continuity to the vias), and candidate vias and pads to check for continuity.
- [repair-bat-trace-annotated.jpg](images/repair-bat-trace-annotated.jpg): magnified view of the torn pad and trace, an exposed via patch, and the surviving end of the `+BAT` trace chosen as the new solder point.
- [repair-bat-wire-wide.jpg](images/repair-bat-wire-wide.jpg): the battery lead soldered back on.

The screen cracked while the badge was being reassembled after this repair, so badge 1 was retired and badge 2 replaced it.

## PCB underside photographs (badge 1)

Sources: [underside close-up](images/pcb-underside-labels.jpg) and [underside overview](images/teardown-overview.jpg), taken on 13 November 2026 after the component-side photographs in the next section.

**The board is marked `QX7613_V1.3_20250525`.** That matches the community reference board designation. It does not show that the component population, flash geometry, chipkey or ROM-download behaviour are the same. The QX7413 V1.1 board in the FCC filing is a different revision.

Locations refer to the underside overview, with the board text upright:

| Visible silkscreen | Location and interpretation |
| --- | --- |
| `DM` | Small round pad near the upper left, next to the antenna end. Conventionally USB D−. |
| `DP` | Small round pad below and slightly right of DM. Conventionally USB D+. |
| `GND` | Several labelled pads, including a large contact near the bottom centre, immediately left of the large `5V` contact. |
| `5V` | Large contact near the bottom centre, right of the large GND contact. |
| `3V3` | Round pad above and right of centre. Separate from 5V and VBAT, and not a USB 5V connection. |
| `VBAT` | Round pad in the right-side group. |
| `TP-RST`, `TP-INT` | Labelled pads on the right. The names fit touch-panel reset and interrupt. They are not evidence of a system reset or bootloader-entry pad. |
| `G-SDA`, `G-SCL` | Labelled pads at the lower right. Routing and function not traced. |
| `MIC`, `L+`, `L-`, `SPK` | More edge labels. They show where connections can go. They do not prove a fitted microphone or speaker, a populated amplifier or working audio. |

The rear casing has two gold charging contacts and two round metal discs that look like magnetic attachments. A PCB meander antenna is at the left end. A flex tail is unplugged, so the assembly is in a different state from the earlier photographs. Black tape covers part of the battery-wire area.

The photographs alone do not show that the battery is disconnected, and a dark screen or tape is not evidence of it. It was confirmed separately that the badge was off and that the battery's disconnected live lead was insulated with tape.

These photographs locate the labelled pads. They do not show electrical continuity, voltages or USB enumeration. USB download-mode entry and the adapter it needs are unverified. Nobody has connected to these pads, read back the flash or written firmware through them. Where the older sections below say the reverse face and its pads were unknown, they describe the evidence before these photographs.

## First teardown photographs (badge 1, 13 November 2026)

By this point badge 1 ran Little Timer v1. Its only route to Bluetooth update mode, a touchscreen hold, did not work on the device, so the badge was opened to look for a wired recovery route. Three photographs were taken. Where noted, they supersede the "not physically inspected" statements in the sections below. Those sections remain the record of the stock-firmware investigation.

Sources: [photo 1: assembly and battery](images/teardown-opened.jpg) and [photo 3: board and crystal](images/pcb-component-side.jpg). Photo 2, a closer shot of the AXS marking, is not published. The marking is also legible in [pcb-bat-pad-closeup.jpg](images/pcb-bat-pad-closeup.jpg). All of them show our badge, not the FCC reference unit.

| Observation | Evidence and limits |
| --- | --- |
| IC marked `AXS / 5106L / 2652` | Readable in photo 2. Confirms an AXS5106L-marked chip on this unit, the touch-controller model the firmware targets. Does not show that the driver behaves correctly or explain the failed holds. `2652` is recorded as a marking, not decoded. |
| Battery label `602040`, `3.7V`, `450mAh` | Readable in photo 1. These are label ratings, not a measured capacity or physical dimensions. Do not assign the FCC reference battery's 600 mAh rating to this unit. |
| Battery red/black leads soldered to the PCB | Visible in all three photographs. No plug-in battery connector is visible. |
| Metal component marked `M24.00 / CZ 64` | Readable in photo 3. Consistent with a 24 MHz crystal marking. Not a measurement of the CPU clock. |
| `ANT` PCB silkscreen | Visible near the metal component and the board corner. Does not identify a recovery or test connection. |
| Screen assembly lifted away, flex connections intact | Visible directly. Two PCB retaining screws are visible, and two side-button assemblies connect through flex circuits. How the case was released was not recorded. |
| Main IC partly hidden by the display flex | Some lettering is visible, but these photographs do not give a complete, reliable part number. The exact SoC suffix is unresolved. |
| PCB revision and recovery pads | These views show no legible PCB revision and no labelled DP/DM/GND/5V pad group, and they do not show the reverse face. (The underside photographs above later showed both.) Do not transfer the FCC board's pad positions to this unit. |
| Audio hardware | No speaker or buzzer is identifiable in the visible area. That does not prove there is none in the complete assembly. |

Opening the enclosure did not by itself restore Bluetooth or give a wired recovery route. These photographs show no electrical measurements, soldering, flash readback or second firmware install. When they were taken, the badge had not yet been checked after opening.

## Original Bluetooth-only investigation

Investigated on **13 November 2026** with badge 1 at **AA:BB:CC:DD:EE:01**. The live BLE captures span about 15:59 to 16:03 UTC. The stock-firmware upload work that came before is in [stock-firmware-ble.md](stock-firmware-ble.md).

**Best supported identification: a JieLi 707N-family E87 badge that reports a 360×360 screen, accepts 368×368 images and runs the stock ZRun-compatible RCSP/Qix firmware.** Its own SDK identifier is `0x0D`, which JieLi's official library calls `JL_CHIP_FLAG_707N_WATCH`. That is much stronger evidence than the product name or the companion app. It does **not** identify the exact chip package, PCB revision, display controller, touch controller or physical flash capacity.

**This unit has no USB port.** That was confirmed by hand during the investigation. Earlier notes called the badge "USB rechargeable", which does not mean it has a USB socket or data interface. The charging contact arrangement was not recorded at this stage, and the investigation used Bluetooth only.

**Touch input and two physical buttons were also confirmed by hand on 13 November 2026.** With the 707N family and the 360×360 screen, they strengthen the match to the reference E87 layout. They do not identify the touch-controller model or the button wiring.

No firmware, media or settings were intentionally changed. The probe connected, read GATT values, subscribed to notifications, ran the existing application authentication and sent documented information requests. It did not bond, bind an app account, enter OTA or test mode, upload files or attempt a flash dump. The probe closed the final connection on purpose, and BlueZ then reported `Connected: no`.

## 1. Inventory and confidence

"Reported" means returned by this badge's firmware. It is direct evidence about the unit, but not a physical measurement or chip marking. "Reference" describes somebody else's researched E87.

| Component / property | Finding for our unit | Evidence / confidence |
| --- | --- | --- |
| Product name | E87 | Advertisement and readable GAP name agree |
| Device address | `AA:BB:CC:DD:EE:01` | Advertisement, BlueZ, RCSP BLE and EDR fields agree |
| Address type | Public, as reported by BlueZ | Observed; not proof of an assigned vendor OUI |
| Chip ecosystem | JieLi | RCSP authentication, vendor SDK fields and Qix protocol |
| Chip family | **707N watch family** | Device SDK type `13`; verified against JieLi's `JLChipFlag` constants |
| Exact SoC marking | **Unknown** | AC707N/AC7076A package variant not physically inspected |
| BR35 / pi32v2 architecture | Strong family-level candidate | Reference E87 firmware uses BR35/pi32v2; not a direct CPU-register observation here |
| CPU clock, cores, RAM/PSRAM | **Unknown** | Not exposed by the inspected queries |
| Screen geometry | **360×360 pixels** | Qix screen-info reply; repeated consistently |
| Image geometry | **368×368 pixels** | Same reply; also consistent with successful earlier JPEG uploads |
| Screen technology / controller / bus | **Not directly identified** | Reference E87 uses RGB565 LCD, ST77916-class controller and QSPI |
| Screen diagonal | 1.7 inches, advertised | From previous notes; not measured |
| Touch capability | **Present** | Confirmed by hand; touch technology and controller unidentified |
| Touch controller | **Unknown; AXS5106L is a reference candidate** | Reference E87 has AXS5106L capacitive touch; touch capability alone cannot distinguish controllers |
| Buttons | **Two physical side buttons** | Count confirmed by hand; earlier notes describe power/settings and Bluetooth functions |
| Button electrical interface | Unknown | Two ADKEY buttons on reference hardware only |
| Physical flash size and manufacturer | **Unknown** | No JEDEC ID, chip inspection or unit-specific dump |
| Protocol memory field | **2020**, raw `e4 07 00 00` | Direct little-endian value; likely free media space in KB, not established physical capacity |
| Battery reading | **37% at 16:02:54 UTC** | Qix battery response; a firmware estimate, not a capacity measurement |
| Charging-status field | `0x00` | Common client interpretation: discharging; no voltage/current measurement |
| Battery chemistry / capacity / dimensions | **Unknown** | Not established from BLE |
| USB port | **Absent** | Confirmed by hand |
| Charging arrangement | Rechargeable; connector/contact details unknown | Earlier notes; no physical inspection |
| Bluetooth version | **Unverified** | "6.0" is an advertising claim from earlier notes, not a measured controller version |
| Bluetooth transport demonstrated | BLE GATT | Multiple successful live connections, queries and earlier uploads |
| Classic Bluetooth support | Not demonstrated | EDR-related fields exist, but generic firmware fields do not prove usable profiles |
| Firmware version field | `V_0.0.0.1` | RCSP attribute 5, decoded by official SDK; may be a generic build value |
| Bootloader version field | `V_3.1.3.0` | RCSP attribute 7, official nibble-based decoding |
| RCSP protocol version | `V2.0` | Attribute 0, raw `20` |
| SDK project string | `jl_sdk_ac697_publish` | Literal returned string; **not evidence that the chip is AC697** |
| Product ID | `0x008B` / **139** | Legacy RCSP identity field |
| Customer ID | `0x0002` / **2** | Same field; not a unit serial number |
| Vendor ID | SDK supplies `0x05D6` / **1494** | **Default inferred by official parser**, not transmitted in our four-byte field |
| PCB marking / revision | Unknown | `qx7613_v1.3` belongs to the reference unit |
| Radio antenna / RF power | Unknown | No RF measurement or teardown |
| Lighting, speaker, microphone, motion/health sensors | Not established | Do not infer hardware from shared watch/audio protocol fields |

Primary identification sources: [JieLi Android RCSP library](https://github.com/Jieli-Tech/Android-JL_Health/blob/ba19b04e286dd116a4e8bae1779878404c1dad04/libs/JL/jl_rcsp_V0.8.0_705-release.aar), [JieLi official RCSP parser](https://github.com/Jieli-Tech/WeChat-Mini-Program-OTA/blob/6db11194ba53e9f0caf08321bbbd683a7d904d60/lib/cjs/jl_rcsp_2.2.0_ota.js). Local decoded evidence: [decoded.json](../evidence/hardware/decoded.json).

## 2. How the chip identification was established

The badge accepted the existing JieLi challenge/response handshake on AE01/AE02. After authentication, RCSP `GetTargetInfo`, command `0x03`, returned 17 length/type/value attributes with success status `0x00`. The complete response was identical across four connections.

The useful discriminator is attribute **6**, raw **`0d`**. To decode it, we downloaded JieLi's official Android RCSP AAR, opened `classes.jar` and read the constant values in `com/jieli/jl_rcsp/constant/JLChipFlag.class`. The class defines **`JL_CHIP_FLAG_707N_WATCH = 13`**. Extracted constants are saved in [jieli-chip-constants.json](../evidence/hardware/jieli-chip-constants.json).

The older-looking project string `jl_sdk_ac697_publish` coexists with that 707N SDK type. Treat it as a firmware project identifier, possibly inherited from shared code. It does not override the explicit chip-family field. Neither value establishes the package suffix or board revision.

The [ElectronicCats reference E87](https://github.com/ElectronicCats/jieli-ble-badge-research/blob/1802a8860d87f02c4c8562721f49ee85f1031dce/README.md) is identified as AC707N/BR35. Its [board firmware patch](https://github.com/ElectronicCats/jieli-ble-badge-research/blob/1802a8860d87f02c4c8562721f49ee85f1031dce/patches/badge/badge-menu.patch) uses the pi32v2 toolchain and describes an ST77916-class LCD and AXS5106L touch controller. Our firmware family and screen geometry fit that reference. A shared family is not enough to copy its pin assignments or to assume identical peripherals.

## 3. Screen and storage information

The successful screen query writes this packet to vendor FD02:

```text
9e c8 00 c6 01 00 01
```

The final `01` is the screen-information selector. Reply on FD01:

```text
9e 74 00 c7 0d 00  01 68 01 68 01 70 01 70 01 e4 07 00 00
```

| Payload offset | Bytes | Meaning |
| --- | --- | --- |
| 0 | `01` | Screen-info response discriminator |
| 1-2 | `68 01` | Screen width, LE16 = **360** |
| 3-4 | `68 01` | Screen height, LE16 = **360** |
| 5-6 | `70 01` | Picture width, LE16 = **368** |
| 7-8 | `70 01` | Picture height, LE16 = **368** |
| 9-12 | `e4 07 00 00` | Memory field, LE32 = **2020** |

Both packet length and additive checksum validate. Geometry decoding follows the original [web client's `getScreenInfoE87`](https://github.com/hybridherbst/web-bluetooth-e87/blob/9e8ba39f48ffb7ef447847b5bf35afc4fe522ed3/web/src/lib/e87-protocol.ts). Two selector-1 queries returned identical results.

An earlier query with no selector, `9e c6 00 c6 00 00`, returned payload `10 01`. That response is kept in the evidence but not read as screen geometry. So an "info" command from a different client may return incomplete results.

Before this query, the 360×360 figure came only from the listing and the reference board. The 368×368 media size is a separate protocol requirement. It is not evidence of a 368-pixel physical panel. The crop, padding or scaling between the two grids has not been measured optically.

The original web parser names the last field `memory`, without units. The reference custom firmware comments describe the corresponding field as free memory in KB. So **about 2020 KB of free media space** is a plausible reading. Neither the total flash size nor the unit of this field was measured. If the unit is KiB, 2020 is 2,068,480 bytes, about 1.97 MiB. Do not call this "2 MB RAM" or "2 MB total flash", or treat it as proof of the reference's 4 MiB NOR.

The existing successful uploads establish JPEG decoding and display operation on this unit. The client and the reference protocol support MJPEG AVI, but nobody has yet watched an animation play on this badge. Panel refresh rate, brightness in nits, gamut, viewing angle, pixel format on the wire to the LCD, and controller part number remain unknown.

## 4. Firmware identity: exact raw fields and corrected decoding

All attribute numbers below are decimal. The table preserves raw values because some community decoders disagree with the vendor implementation.

| Attribute | Raw value | Interpretation |
| --- | --- | --- |
| 0 | `20` | RCSP protocol `V2.0` |
| 1 | `00000000` | Generic power/volume information; all zero, not a valid charge measurement here |
| 2 | `aabbccddee010e00` | EDR-address field = badge address; profile mask `0x0E`; connection status `0` |
| 4 | `000000040000` | Function mask `0x00000004`, current function `0`, additional flags `0`; generic SDK maps bit 2 to RTC |
| 5 | `0001` | Device version code 1 → **`V_0.0.0.1`** |
| 6 | `0d` | **707N watch SDK family** |
| 7 | `3130` | Bootloader version code `0x3130` → **`V_3.1.3.0`** |
| 8 | `00010100` | Single-backup flag; bootloader required; single-backup transport BLE; fourth byte retained without interpretation |
| 9 | `000000` | Mandatory-upgrade, requested-OTA and expanded-mode fields all zero |
| 10 | `0002008b` | Legacy **customer ID 2, product ID 139**; vendor ID defaults to `0x05D6` in official parser |
| 11 | 16 bytes; retained in evidence | SDK product authentication-key field; not a unit serial or verified flash chipkey |
| 12 | `6a6c5f73646b5f61633639375f7075626c697368` | ASCII **`jl_sdk_ac697_publish`** |
| 13 | `0110021c` | RCSP transmit limit **272**, receive limit **540**, from the device's perspective |
| 17 | `00aabbccddee01` | BLE-only flag `0`; BLE address matches scanned address |
| 18 | `00` | Generic emitter/peripheral-mode fields zero |
| 19 | `0404` | Generic capability flags; vendor parser identifies search-device support; raw bytes retained |
| 21 | `00000007` | File-transfer capability mask; vendor parser enables per-packet CRC16, device-aware filenames and small-file contacts transfer |

These capability flags describe firmware declarations. They do not prove that an alarm interface, speaker, contacts feature, SD socket or other physical peripheral exists.

Three fields are easy to decode wrongly:

1. **Attribute 13 is not firmware `1.16.2.28`.** Splitting `01 10 02 1c` into four dotted decimal numbers is misleading. JieLi documents it as two protocol MTUs: `0x0110 = 272` and `0x021C = 540`. These are application packet limits, not the negotiated BLE ATT MTU. [Vendor MTU documentation](https://doc.zh-jieli.com/SDKWiki/master/Jieli-Tech/WeChat-Mini-Program-OTA/3-bluetooth/2-ble-data-handler.html).
2. **Attribute 10 is not a transmitted VID of `0x0002`.** The vendor parser distinguishes a six-byte VID/PID/UID form from this four-byte UID/PID form. For ours it inserts vendor ID 1494 and decodes customer ID 2 and product ID 139. The generic community decoder misses that distinction.
3. **The version fields use nibbles.** Attribute 7 happens to spell ASCII `10`, but the official version decoder treats it as hexadecimal `0x3130`, yielding `V_3.1.3.0`. Attribute 5 yields `V_0.0.0.1`. These are the reported RCSP values. The consumer-facing ZRun firmware build string was not obtained.

The actual captured response was passed through JieLi's official JavaScript `ResponseTargetInfo` parser. Its output is in [official-sdk-decoded.json](../evidence/hardware/official-sdk-decoded.json). Some fields in that output are parser defaults for absent attributes. Do not read an absent attribute as a measured false or zero value. [tools/decode_hardware.py](../tools/decode_hardware.py) is a standalone offline decoder.

## 5. Battery and power

The useful battery path is Qix `COMMAND_REQ_DATA` (`0x29`) with selector `0x80`, written to FD02:

```text
Request:  9e aa 00 29 01 00 80
Response: 9e 57 09 27 02 00 00 25
Payload:                    00 25
```

The reply validates and means status/mode `0x00`, level `0x25` = **37%**. The client convention interprets mode 0 as discharging. The badge also sent `0x21` responses around the battery reply. Their role was not decoded. This query worked after authentication without running the reference client's full bootstrap, setting the clock or changing settings. See the original [battery-query implementation](https://github.com/hybridherbst/web-bluetooth-e87/blob/9e8ba39f48ffb7ef447847b5bf35afc4fe522ed3/web/src/lib/e87-protocol.ts).

Two other battery interfaces were misleading:

| Interface | Actual result | Conclusion |
| --- | --- | --- |
| Standard Battery Level `2A19` | Successful read with **zero-length value** | No usable percentage; must not turn empty data into 0% |
| RCSP public system-info attribute 0 | Byte `00` | Inconsistent with the simultaneous Qix 37%; treat as unpopulated/stub data |
| RCSP target-info power fields | All zero | Also unsuitable for charge reporting on this firmware |

The 37% reading shows a working charge-status path. It says nothing about battery capacity. Battery voltage, charge current, actual runtime, protection circuit, charger IC and cell markings remain unidentified. Earlier notes record an advertised 30-hour runtime, which has not been tested.

## 6. Bluetooth identity and GATT map

Advertisement fingerprint:

```text
Name:                 E87
Address:              AA:BB:CC:DD:EE:01
Address type:         public (BlueZ)
Manufacturer key:     0x6DB3
Manufacturer payload: aa bb cc dd ee 01 16 06
Advertised service:   0000fd00-0000-1000-8000-00805f9b34fb
Appearance:           0x00C0 (BlueZ)
Advertising flags:    0x05 (BlueZ)
```

The first six manufacturer bytes equal the badge address in displayed order. The final `16 06` bytes are an opaque identifier. No mapping to revision, battery or Bluetooth version was validated. The manufacturer-data key is a protocol fingerprint, not evidence of the SoC vendor's assigned company number. RSSI varied with location. The initial scan read -78 dBm, which is not a hardware sensitivity figure.

Four GATT services were enumerated. In the table, standard UUIDs expand to `0000xxxx-0000-1000-8000-00805f9b34fb` and vendor FDxx UUIDs expand to `c2e6xxxx-e966-1000-8000-bef9c223df6a`.

| Service | Characteristic | Bleak handle | Properties | Observation |
| --- | --- | ---: | --- | --- |
| 1800 | 2A00 | 2 | Read, write | Read `45 38 37` = E87 |
| AE00 | AE01 | 5 | Write without response | Authentication and RCSP requests |
| AE00 | AE02 | 7 | Notify | Auth and RCSP replies |
| Vendor FD00 | Vendor FD02 | 11 | Write, write without response | Qix requests |
| Vendor FD00 | Vendor FD01 | 13 | Notify | Screen and battery replies |
| Vendor FD00 | Vendor FD03 | 16 | Read, write, notify | Read value below |
| Vendor FD00 | Vendor FD04 | 19 | Write without response | Purpose not established here |
| Vendor FD00 | Vendor FD05 | 21 | Notify | Subscribed; no identifying payload received |
| 180F | 2A19 | 25 | Read, notify | Empty read |

These are the handles exposed by Bleak/BlueZ, not an independently captured ATT value-handle map. Full service handles, properties, descriptors and read results are saved in [ble-inventory.json](../evidence/hardware/ble-inventory.json). Notification CCC descriptors `2902` were present at handles 9, 15, 18, 23 and 27. The first four read `0000` before subscriptions, and the battery descriptor read empty.

FD03's 20-byte read value was consistently:

```text
9e 1b d2 49 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
```

It resembles a padded Qix frame with opcode `0x49`. The shared opcode table calls that video-dial information. It was not interpreted as a model, serial, memory size or hardware revision.

There was **no exposed standard Device Information Service `180A`**. So manufacturer, model, serial, hardware and firmware strings could not be read through standard DIS characteristics. No HID service was enumerated. These are statements about the exposed GATT database, not proof that the firmware or chip lacks other modes.

The advertised standard-base FD00 UUID and the vendor-base FD00 GATT service are different UUIDs. BlueZ's device summary includes advertised and resolved UUIDs together, so it lists five entries even though Bleak enumerated four actual services.

No pairing or bonding was needed. The final BlueZ state was unpaired, unbonded, untrusted and disconnected. During the investigation, repeated discovery and reconnection worked without a recorded button press. That does not show that the badge advertises indefinitely or recovers reliably when unattended.

The ATT MTU and controller version were not independently measured. Bleak reported a default write-without-response size of 20 in this inventory, and earlier large uploads succeeded. Neither that default nor RCSP's 272/540 limits should be labelled the negotiated radio MTU. `btmon` ran without root on the host and had no monitor-channel privileges, so there is no HCI version or features capture. Host Bluetooth permissions and configuration were left unchanged.

## 7. Generic system information

RCSP `GetSysInfo` command `0x07`, function `0xFF`, all-attributes mask returned success and these seven attributes:

| Type | Raw | Community name / limited interpretation |
| --- | --- | --- |
| 0 | `00` | Battery; unpopulated for practical purposes here |
| 2 | `04000000000000000000000002000000000000000000000000` | Storage/music-device status structure; no validated physical capacity extracted |
| 5 | `414c4c` | File-type string `ALL` |
| 6 | `00` | Current mode |
| 9 | `00` | Emitter mode |
| 10 | `00000000000000` | Emitter connection status |
| 15 | `00` | Phone status |

The firmware reuses a watch/audio-oriented framework. Fields named music, phone, RTC or emitter are not evidence of a microphone, speaker, radio tuner, SD card or external storage socket. The `ALL` file type does not prove that every file format can be decoded.

## 8. Comparison with the reference hardware

How the ElectronicCats research unit compares with our badge, and what that comparison cannot establish:

| Reference E87 detail | Relationship to our badge |
| --- | --- |
| AC707N / BR35 | Consistent with our vendor-decoded 707N-family report |
| 360×360 RGB565 LCD, QSPI, ST77916-class | Geometry agrees; controller, pixel format and bus remain reference-only |
| AXS5106L touch | Touch capability confirmed by hand; AXS5106L unverified at this stage. The same project documents a different controller on DG01 variants |
| Two ADKEY buttons | Two physical buttons confirmed by hand; resistor ladder and pins unverified |
| 4 MB NOR flash | Plausible reference capacity; not measured here |
| PCB `qx7613_v1.3` | No board view for comparison |
| Reported USB PID `1558` | Reference identifier only; our unit has no USB port and no USB ID was obtained |

Source: [reference hardware table](https://github.com/ElectronicCats/jieli-ble-badge-research/blob/1802a8860d87f02c4c8562721f49ee85f1031dce/README.md) and [reference board implementation](https://github.com/ElectronicCats/jieli-ble-badge-research/blob/1802a8860d87f02c4c8562721f49ee85f1031dce/patches/badge/badge-menu.patch). Nothing here establishes firmware interchangeability or a recovery route for our unit. RCSP product ID 139 is a different identifier namespace from a USB PID.

Previous notes also record 1.7-inch screen size, approximately 53 mm diameter × 10 mm thickness, Bluetooth 6.0, 30-hour battery life, video up to 15 seconds and multicolour lighting. These remain advertised claims, not measurements. Commercial use of the name AC7076A does not resolve our exact chip marking.

## 9. What is needed for a complete bill of materials

Bluetooth identified the firmware family and several real capabilities, but the stock-firmware queries do not give a complete bill of materials. Each open question needs specific evidence:

| Remaining question | Evidence that would settle it |
| --- | --- |
| Exact SoC package and board revision | Legible chip top marking and both PCB faces |
| Physical flash manufacturer/capacity | Flash package marking or an independently verified JEDEC read; distinguish internal and external flash |
| RAM/PSRAM and operating clock | Matching part datasheet plus unit-specific firmware configuration or diagnostic registers |
| Display controller and interface | LCD flex/part markings, board tracing, or matching factory driver from this unit's firmware |
| Touch controller | IC/flex markings, verified I²C identity or a unit-specific driver |
| Battery capacity/chemistry | Cell label plus charge/discharge measurement; percentage alone cannot establish mAh |
| Charger, regulator, protection ICs | Board markings and circuit tracing |
| Charging contacts and internal data pads | Physical inspection; absence of an external USB port does not establish whether internal data pads exist |
| Bluetooth specification/features | Remote-controller HCI version/features capture, with proper host monitor access; exact part documentation as a cross-check |
| Brightness, runtime, dimensions | Physical measurements under stated conditions |
| Exact stock build and recovery | Unit-specific firmware identification, a verified backup and an appropriate recovery interface |

At this stage there was no opening, electrical probing, factory-mode entry or flash extraction. Reference dumps and prebuilt firmware are not backups of this badge. The next physical step was to document the exterior and charging contacts and, if the enclosure could be opened safely, to read the board, chip, flex and battery markings.

## 10. Reproduction and evidence

Run the probe from a normal terminal with system Bluetooth access. Keep the badge in Bluetooth mode on its **stock** firmware. Each tool takes the badge address explicitly. See [tools/README.md](../tools/README.md) for arguments and environment.

```bash
python tools/probe_hardware.py --address AA:BB:CC:DD:EE:01 > hardware-probe.log 2>&1
python tools/decode_hardware.py
```

`probe_hardware.py` targets only the given badge address, scans for eight seconds, applies an overall 100-second limit and disconnects on exit. It reads available GATT values/descriptors, subscribes, authenticates, asks for screen info and battery data, then requests RCSP target/system info. GATT subscriptions and authentication require writes even though the application commands are information queries. It does not install or invoke the research firmware tools. A repeat run overwrites `ble-inventory.json`, so copy it elsewhere first if you want to keep it.

| Artifact | Contents |
| --- | --- |
| [tools/probe_hardware.py](../tools/probe_hardware.py) | Bounded live probe |
| [tools/decode_hardware.py](../tools/decode_hardware.py) | Offline TLV, Qix length/checksum and identity decoder |
| [ble-probe-final.log](../evidence/hardware/ble-probe-final.log) | Final timestamped read/write/notification transcript |
| [ble-inventory.json](../evidence/hardware/ble-inventory.json) | Final advertisements, GATT tree, reads, raw queries and replies |
| [decoded.json](../evidence/hardware/decoded.json) | Clean decoded fields with full raw TLVs |
| [official-sdk-decoded.json](../evidence/hardware/official-sdk-decoded.json) | Cross-check using vendor JavaScript parser on the earlier identical identity response |
| [jieli-chip-constants.json](../evidence/hardware/jieli-chip-constants.json) | Constants extracted from vendor Android library |
| [bluez-device-info.txt](../evidence/hardware/bluez-device-info.txt) | Final device properties, including disconnected state |
| `evidence/hardware/ble-inventory-{first,second,third}.json` | Earlier probes; second includes selectorless screen query, third includes successful screen query |
| `evidence/hardware/ble-probe-{first,second,third}.log` | Earlier transcripts |
| [source-provenance.json](../evidence/hardware/source-provenance.json) | Research source revisions and artifact hashes |
| [stock-firmware-ble.md](stock-firmware-ble.md) | Earlier stock-firmware client work and successful media transfers |

All badge addresses in the evidence files are redacted to `AA:BB:CC:DD:EE:01`. A host USB inventory captured at the time is not published. It listed only the host's own devices and did not involve the badge.

Research sources were inspected at these revisions, without changing the existing client installation:

| Source | Revision | Use |
| --- | --- | --- |
| [ElectronicCats research](https://github.com/ElectronicCats/jieli-ble-badge-research/tree/1802a8860d87f02c4c8562721f49ee85f1031dce) | `1802a8860d87f02c4c8562721f49ee85f1031dce` | Reference board and query formats |
| [Original web client](https://github.com/hybridherbst/web-bluetooth-e87/tree/9e8ba39f48ffb7ef447847b5bf35afc4fe522ed3) | `9e8ba39f48ffb7ef447847b5bf35afc4fe522ed3` | Screen selector, geometry and battery parsing |
| [JieLi official OTA SDK](https://github.com/Jieli-Tech/WeChat-Mini-Program-OTA/tree/6db11194ba53e9f0caf08321bbbd683a7d904d60) | `6db11194ba53e9f0caf08321bbbd683a7d904d60` | Authoritative RCSP identity/version/MTU decoding |
| [JieLi official Android Health SDK](https://github.com/Jieli-Tech/Android-JL_Health/tree/ba19b04e286dd116a4e8bae1779878404c1dad04) | `ba19b04e286dd116a4e8bae1779878404c1dad04` | Numeric 707N chip-family constant |

The transfer fix and earlier upload scripts were left unchanged.
