import asyncio, os
import pytest
from picard.adapters.waters_masslynx_note_adapter import WatersMasslynxNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("WATERS_MASSLYNX_TOKEN"),
    reason="WATERS_MASSLYNX_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("WATERS_MASSLYNX_TOKEN"), reason="WATERS_MASSLYNX_TOKEN not set")


def test_waters_masslynx_note_round_trip():
    async def _run():
        a = WatersMasslynxNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "waters-masslynx-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("WATERS_MASSLYNX_TOKEN"), reason="WATERS_MASSLYNX_TOKEN not set")


def test_waters_masslynx_note_health():
    async def _run():
        a = WatersMasslynxNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
