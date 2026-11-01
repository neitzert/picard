import asyncio, os
import pytest
from picard.adapters.fmc_ag_note_adapter import FmcAgNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("FMC_AG_TOKEN"),
    reason="FMC_AG_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("FMC_AG_TOKEN"), reason="FMC_AG_TOKEN not set")

def test_fmc_ag_note_round_trip():
    async def _run():
        a = FmcAgNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "fmc-ag-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("FMC_AG_TOKEN"), reason="FMC_AG_TOKEN not set")

def test_fmc_ag_note_health():
    async def _run():
        a = FmcAgNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
