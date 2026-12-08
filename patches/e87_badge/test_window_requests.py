"""Regressions from the physical badge's tail-first transfer request."""

import asyncio

import pytest

from e87_badge.const import FLAG_COMMAND, FLAG_DATA
from e87_badge.errors import E87TransferAborted
from e87_badge.frame import build_fe_frame, parse_fe_frame
from e87_badge.notify import NotifyBus
from e87_badge.protocol import UploadSession


def request(bus, offset, size, sequence=1):
    body = bytes((sequence, 0)) + size.to_bytes(2, "big") + offset.to_bytes(4, "big")
    bus.push(build_fe_frame(FLAG_DATA, 0x1D, body))


@pytest.mark.parametrize("first_offset,first_size", [(490, 3920), (0, 3920)])
async def test_requested_prefix_is_sent_even_after_reaching_eof(first_offset, first_size):
    data = bytes(i % 251 for i in range(1474))
    bus = NotifyBus()
    writes = []
    payloads = []

    async def write(raw):
        frame = parse_fe_frame(raw)
        writes.append(frame)
        if frame.flag == FLAG_DATA and frame.cmd == 0x01:
            payloads.append(frame.body[5:])
            if sum(map(len, payloads)) == len(data) - first_offset:
                request(bus, 0, 490, 2)
            elif sum(map(len, payloads)) == len(data) - first_offset + 490:
                bus.push(build_fe_frame(FLAG_COMMAND, 0x20, b"\x03"))
        elif frame.cmd == 0x20:
            bus.push(build_fe_frame(FLAG_COMMAND, 0x1C, b"\x04\x00"))

    request(bus, first_offset, first_size)
    session = UploadSession(write, write, bus)
    await asyncio.wait_for(session._phase9_transfer(data, 490, "jpg"), timeout=1)
    assert b"".join(payloads[:-1]) == data[first_offset:]
    assert payloads[-1] == data[:490]
    assert writes[-1].cmd == 0x1C


async def test_repeated_requests_abort_instead_of_looping_forever():
    bus = NotifyBus()
    writes = []

    async def write(raw):
        frame = parse_fe_frame(raw)
        writes.append(frame)
        if frame.flag == FLAG_DATA:
            request(bus, 0, 490)

    request(bus, 0, 490)
    session = UploadSession(write, write, bus)
    with pytest.raises(E87TransferAborted, match="more than 8 times"):
        await asyncio.wait_for(session._phase9_transfer(b"x" * 490, 490, "jpg"), timeout=1)
    assert len([frame for frame in writes if frame.flag == FLAG_DATA]) == 8
    assert writes[-1].cmd == 0x1C
