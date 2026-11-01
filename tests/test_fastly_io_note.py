import asyncio, os
import pytest
from picard.adapters.fastly_io_note_adapter import FastlyIoNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FASTLY_IO_TOKEN"),
    reason="FASTLY_IO_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("FASTLY_IO_TOKEN"), reason="FASTLY_IO_TOKEN not set")


def test_fastly_io_note_round_trip():
    async def _run():
        a = FastlyIoNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "fastly-io-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("FASTLY_IO_TOKEN"), reason="FASTLY_IO_TOKEN not set")


def test_fastly_io_note_health():
    async def _run():
        a = FastlyIoNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
