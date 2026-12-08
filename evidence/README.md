# Evidence

Raw captures behind [docs/hardware.md](../docs/hardware.md) and [docs/stock-firmware-ble.md](../docs/stock-firmware-ble.md). All were taken on 13 November 2026 from badge 1 running its **stock** firmware. Every badge Bluetooth address, including where it appears inside manufacturer data and RCSP fields, is redacted to `AA:BB:CC:DD:EE:01`.

## early-ble/

First contact through the [e87_badge](https://github.com/jumpingmushroom/e87_badge) client.

| File | Contents |
| --- | --- |
| `gatt-services.json` | GATT services and characteristics with their properties (AE00 upload, vendor FD00, battery, GAP) |
| `first-upload.log` | The failed first JPEG upload: the badge asked for the tail before the prefix, and the unpatched client stopped early |
| `hello-upload-fixed.log` | First retry with the transfer fix. The badge was not advertising and the connection fallback crashed before any upload |
| `hello-upload-restarted.log` | Successful patched upload of "Hello", including the late prefix request, ending with SESSION_CLOSE status 0 |
| `persistent-session.log` | Two uploads on one connection with 60 s idle between them ([tools/test_persistent_session.py](../tools/test_persistent_session.py)) |

## hardware/

Identification of the chip family, screen, battery path and GATT map.

| File | Contents |
| --- | --- |
| `ble-inventory.json` | Final probe: advertisement, full GATT tree with reads and descriptors, raw Qix and RCSP queries and replies |
| `ble-inventory-first.json`, `-second.json`, `-third.json` | Earlier probe runs. The second includes the selectorless screen query, and the third includes the successful screen-info query |
| `ble-probe-first.log` … `ble-probe-final.log` | JSON-lines transcripts (reads, writes, notifications) of the probe runs by [tools/probe_hardware.py](../tools/probe_hardware.py). `ble-probe-final.log` is the final read-only probe |
| `bluez-device-info.txt` | `bluetoothctl info` after the final probe (unpaired, disconnected) |
| `decoded.json` | Output of [tools/decode_hardware.py](../tools/decode_hardware.py): TLV-decoded RCSP target and system info, Qix screen and battery replies, with the raw values |
| `official-sdk-decoded.json` | The same identity response passed through JieLi's official JavaScript RCSP parser, as a cross-check |
| `jieli-chip-constants.json` | `JLChipFlag` constants extracted from JieLi's Android RCSP library (`JL_CHIP_FLAG_707N_WATCH = 13`) |
| `source-provenance.json` | Revisions of the research sources consulted, and hashes of downloaded artifacts |
| `fcc-sources.json` | Download URLs, sizes and SHA-256 hashes of the FCC exhibits described in [Teardown references](#teardown-references) |

## Teardown references

Retrieved 13 November 2026 (links only). These are photographs of the FCC test sample, **not of our badges**. They cannot establish our PCB revision, battery capacity, component markings or safe opening method.

### Best match found

FCC ID **2BTHH-E87**, Shenzhen Leyouzhichuang Technology Co., Ltd., application 11 December 2025. Lab report CISRR25112622701. Photographs © their respective owners.

- [Internal photographs](https://fccid.io/2BTHH-E87/Internal-Photos/Internal-Photographs-8880513), official filing exhibit mirrored by FCCID.io, two pages (report pages 60 and 61).
- [External photographs](https://fccid.io/2BTHH-E87/External-Photos/External-Photographs-8880511), two pages (report pages 58 and 59).
- [Letter of model difference](https://fccid.io/2BTHH-E87/Letter/Letter-of-Model-Difference-8880509).

**The PDFs and images are not mirrored in this repository.** They belong to the applicant and the test laboratory, so follow the links above. [hardware/fcc-sources.json](hardware/fcc-sources.json) records each exhibit's download URL, size, retrieval time and SHA-256. Use it to check that a copy you download matches the one examined here. Those hashes matched the values shown on the exhibit pages when retrieved.

The image numbers below follow the extraction made at the time with Poppler `pdfimages -png`:

- External photographs: the rear casing with its two charging contacts (image 4) and the front casing (image 2).
- Internal photographs: the opened assembly with front screen, back shell, board and battery (image 1), the board underside with DP and DM labels (image 2), and the component side with the board revision marking (image 4).

### Observations and limits

The exterior has a round screen, safety-pin back and two exposed charging contacts. The supplied charging lead has a two-contact magnetic head. The opened photograph shows a detached front screen assembly connected by flexible ribbons, with the rear cup intact. **Opening from the screen side is inferred from how the parts lie in that photograph. No filing documents an opening procedure.** There is no demonstrated tool position, release sequence, adhesive specification or heat recommendation.

The component-side board marking reads **QX7413 V1.1 / 20250822**, and the touch chip is marked **AXS 5106L**. The underside photograph shows **DP**, **DM**, **GND** and **5V** labels. These labels are reference evidence only. Check them on your own unit before wiring. The battery in the filing is marked 3.7 V, 600 mAh, 2.22 Wh, model 603040. Do not assume that capacity for another unit without inspecting it.

The model-difference letter lists E87/E87S/E88/E89/E90/E91/E92 but contains a suspicious generic "Wireless Doorbell" product description. Do not use that letter as sole evidence that every marketed model has the same internals.

### Other leads, not opening instructions for our unit

- [Saqoosha's Beambox Nano-Badge investigation](https://zenn.dev/saqoosha/articles/beambox-nano-badge-1-bricked?locale=en): actual board photographs and a USB-dongle recovery account, but different YH-GS-NANO-V0.2 / JL701N hardware with USB-C. Not a pad map or recovery recipe for ours.
- [ElectronicCats' E87 research](https://github.com/ElectronicCats/jieli-ble-badge-research): relevant firmware and wired-recovery documentation, but no mechanical case-opening tutorial found.
- [52audio's T-HD teardown link](https://www.52audio.com/archives/260343.html): links to the original WeChat photo teardown (not reachable by web fetch). Syndicated text describes front-screen removal, but it is a three-button USB-C/JL7014F5/CST810 variant, not a confirmed match.

Searches included English E87/ZRun teardown/disassembly, Chinese electronic-badge teardown terms, Beambox/Nano-Badge and FCC internal-photo filings. None of them turned up a step-by-step opening tutorial that clearly matches our unit.

Photographs of our own badges are in [docs/images/](../docs/images/), with their EXIF metadata stripped.
