"""Host-only transport adjustment; the firmware bytes are unchanged.

FD02 feeds a byte-stream parser in installed v3. Send each Qix frame as
MTU-sized ordinary ATT writes rather than an oversized GATT long write.
Wait up to 30 seconds for the complete frame write, including C0 erase.
Never retry any fragment after an uncertain write.
"""
import asyncio
import concurrent.futures
import logging
import time

from bleak.exc import BleakError
from qix_ble.errors import BleConnectionError
from qix_ble.service import CHAR_FD02_WRITE
from qix_ble.transport import QixTransport

log = logging.getLogger(__name__)


def split_frame(encoded, mtu):
    if not 23 <= mtu <= 517:
        raise ValueError(f'Unexpected ATT MTU: {mtu}')
    # ATT payload <= MTU-3, and <=512-byte attribute-value maximum.
    size = min(mtu - 3, 512)
    return [encoded[i:i+size] for i in range(0, len(encoded), size)]


async def write_fragments(client, fragments, response):
    for fragment in fragments:
        await client.write_gatt_char(CHAR_FD02_WRITE, fragment, response=response)


class BoundedTransport(QixTransport):
    write_timeout = 30.0

    def send_raw(self, frame, response=False):
        if not self._client or not self._client.is_connected:
            raise BleConnectionError('not connected')
        fragments = split_frame(frame.encode(), self._client.mtu_size)
        started = time.monotonic()
        fut = asyncio.run_coroutine_threadsafe(
            write_fragments(self._client, fragments, response), self._loop)
        try:
            fut.result(timeout=self.write_timeout)
        except (BleakError, concurrent.futures.TimeoutError) as exc:
            fut.cancel()
            # Cancellation cannot undo an already accepted write: stop, never retry.
            log.error('Write uncertain: cmd=0x%02x fragments=%d elapsed=%.3fs',
                      frame.cmd, len(fragments), time.monotonic()-started)
            raise BleConnectionError('ATT frame write failed; no retry') from exc
        elapsed = time.monotonic()-started
        if frame.cmd == 0xc0 or elapsed >= 2:
            log.info('Write completed: cmd=0x%02x fragments=%d elapsed=%.3fs',
                     frame.cmd, len(fragments), elapsed)

    def ensure_mtu(self, minimum=247, timeout=10.0):
        """Learn the negotiated ATT MTU; never start a slow 20-byte transfer.

        Bleak reports a default of 23 unless _acquire_mtu() succeeded. The qix
        library calls it once at connect and silently skips failures (seen on
        15 Nov 2026: a 29-minute upload at MTU 23). Retry once after
        authentication, then refuse before any update command is sent."""
        backend = getattr(self._client, '_backend', self._client)
        if getattr(backend, '_mtu_size', None) is None and hasattr(backend, '_acquire_mtu'):
            try:
                asyncio.run_coroutine_threadsafe(backend._acquire_mtu(), self._loop).result(timeout=timeout)
            except Exception as exc:  # report, then fall through to the check
                log.warning('MTU acquire failed: %r', exc)
        mtu = getattr(backend, '_mtu_size', None)
        if mtu is None:
            # Fallback (16 Nov 2026: AcquireWrite -> NotAuthorized): BlueZ also
            # exposes the negotiated MTU per characteristic ("MTU" property),
            # which bleak reports as max_write_without_response_size = MTU - 3.
            try:
                sizes = [c.max_write_without_response_size
                         for svc in self._client.services for c in svc.characteristics]
                if sizes and max(sizes) > 20:
                    mtu = max(sizes) + 3
                    log.info('ATT MTU from characteristic property: %d', mtu)
            except Exception as exc:
                log.warning('MTU property read failed: %r', exc)
        if mtu is None or mtu < minimum:
            raise BleConnectionError(f'ATT MTU {mtu}: refusing transfer below {minimum}; reconnect first')
        return mtu
