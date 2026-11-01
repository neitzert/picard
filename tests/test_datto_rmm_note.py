import asyncio, os
import pytest
from picard.adapters.datto_rmm_note_adapter import DattoRmmNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("DATTO_RMM_TOKEN"),
    reason="DATTO_RMM_TOKEN not set",
)


@pytest.mark.skipif(not os.getenv("DATTO_RMM_TOKEN"), reason="DATTO_RMM_TOKEN not set")

def test_datto_rmm_note_round_trip():
    async def _run():
        a = DattoRmmNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "datto-rmm-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())

@pytest.mark.skipif(not os.getenv("DATTO_RMM_TOKEN"), reason="DATTO_RMM_TOKEN not set")

def test_datto_rmm_note_health():
    async def _run():
        a = DattoRmmNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
