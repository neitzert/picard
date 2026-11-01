import asyncio, os
import pytest
from picard.adapters.hdf5_note_adapter import Hdf5NoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("HDF5_TOKEN"),
    reason="HDF5_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("HDF5_TOKEN"), reason="HDF5_TOKEN not set")

def test_hdf5_note_round_trip():
    async def _run():
        a = Hdf5NoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "hdf5-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("HDF5_TOKEN"), reason="HDF5_TOKEN not set")

def test_hdf5_note_health():
    async def _run():
        a = Hdf5NoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
