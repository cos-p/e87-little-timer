"""Hardware experiment: two image uploads on one BLE connection, no reconnect.

Needs the stock badge firmware (e87_badge protocol), not Little Timer.
"""

import argparse
import asyncio
import logging
import os
import re
import time

ADDRESS = None
FONT = "/usr/share/fonts/liberation/LiberationSans-Regular.ttf"
log = logging.getLogger("persistent_session")


async def main():
    from bleak import BleakScanner
    from e87_badge import E87Client

    device = await BleakScanner.find_device_by_address(ADDRESS, timeout=15)
    if device is None:
        raise RuntimeError("Badge is not advertising; enable Bluetooth mode once")
    async with E87Client(device) as badge:
        # Private transport used only to observe link state in this experiment.
        transport = badge._client
        log.info("SINGLE_CONNECTION_ESTABLISHED")
        await badge.send_text("LINK 1", size=72, colour="white", font=FONT)
        log.info("FIRST_UPLOAD_RETURNED connected=%s", transport.is_connected)
        start = time.monotonic()
        for second in range(1, 61):
            await asyncio.sleep(1)
            if not transport.is_connected:
                raise RuntimeError(
                    f"Badge disconnected after {time.monotonic() - start:.1f}s idle; "
                    "no reconnection attempted"
                )
            if second % 15 == 0:
                log.info("IDLE_CHECK elapsed=%.1fs connected=True", time.monotonic() - start)
        log.info("SECOND_UPLOAD_START same_transport=%s", badge._client is transport)
        await badge.send_text("LINK 2", size=72, colour="cyan", font=FONT)
        log.info("SECOND_UPLOAD_RETURNED connected=%s", transport.is_connected)
        log.info("EXPERIMENT_FINISHED; now intentionally disconnecting")


async def bounded_main():
    async with asyncio.timeout(180):
        await main()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--address", default=os.environ.get("E87_ADDRESS"),
                        help="badge Bluetooth address, e.g. AA:BB:CC:DD:EE:FF (or set E87_ADDRESS)")
    parser.add_argument("--font", default=FONT, help="TrueType font for the test text (default: %(default)s)")
    args = parser.parse_args()
    if not args.address:
        parser.error("a badge address is required: pass --address AA:BB:CC:DD:EE:FF or set E87_ADDRESS")
    ADDRESS = args.address.strip().upper()
    if not re.fullmatch(r"([0-9A-F]{2}:){5}[0-9A-F]{2}", ADDRESS):
        parser.error(f"--address {ADDRESS!r} is not a Bluetooth MAC address (AA:BB:CC:DD:EE:FF)")
    FONT = args.font
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        asyncio.run(bounded_main())
    except Exception:
        log.exception("EXPERIMENT_FAILED")
        raise SystemExit(1)
