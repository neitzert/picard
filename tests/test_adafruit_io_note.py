import asyncio, os
import pytest
from picard.adapters.adafruit_io_note_adapter import AdafruitIoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ADAFRUIT_IO_TOKEN"),
    reason="ADAFRUIT_IO_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ADAFRUIT_IO_TOKEN"), reason="ADAFRUIT_IO_TOKEN not set")


def test_adafruit_io_note_round_trip():
    async def _run():
        a = AdafruitIoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "adafruit-io-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ADAFRUIT_IO_TOKEN"), reason="ADAFRUIT_IO_TOKEN not set")


def test_adafruit_io_note_health():
    async def _run():
        a = AdafruitIoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
