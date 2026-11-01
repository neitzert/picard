import asyncio, os
import pytest
from picard.adapters.spiffe_note_adapter import SpiffeNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("SPI_BUS_NUMBER"),
    reason="SPI_BUS_NUMBER not set",
)



@pytest.mark.skipif(not os.getenv("SPIFFE_TOKEN"), reason="SPIFFE_TOKEN not set")


def test_spiffe_note_round_trip():
    async def _run():
        a = SpiffeNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "spiffe-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("SPIFFE_TOKEN"), reason="SPIFFE_TOKEN not set")


def test_spiffe_note_health():
    async def _run():
        a = SpiffeNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
