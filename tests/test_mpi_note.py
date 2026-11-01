import asyncio, os
import pytest
from picard.adapters.mpi_note_adapter import MpiNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("MPI_TOKEN"),
    reason="MPI_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("MPI_TOKEN"), reason="MPI_TOKEN not set")

def test_mpi_note_round_trip():
    async def _run():
        a = MpiNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "mpi-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("MPI_TOKEN"), reason="MPI_TOKEN not set")

def test_mpi_note_health():
    async def _run():
        a = MpiNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
