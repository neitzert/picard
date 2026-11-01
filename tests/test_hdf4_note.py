import asyncio, os
import pytest
from picard.adapters.hdf4_note_adapter import Hdf4NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("HDF4_TOKEN"),
    reason="HDF4_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("HDF4_TOKEN"), reason="HDF4_TOKEN not set")


def test_hdf4_note_round_trip():
    async def _run():
        a = Hdf4NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "hdf4-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("HDF4_TOKEN"), reason="HDF4_TOKEN not set")


def test_hdf4_note_health():
    async def _run():
        a = Hdf4NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
