import asyncio, os
import pytest
from picard.adapters.estuary_note_adapter import EstuaryNoteAdapter
import os

pytestmark = pytest.mark.skipif(
    not os.getenv("ESTUARY_TOKEN"),
    reason="ESTUARY_TOKEN not set",
)



@pytest.mark.skipif(not os.getenv("ESTUARY_TOKEN"), reason="ESTUARY_TOKEN not set")


def test_estuary_note_round_trip():
    async def _run():
        a = EstuaryNoteAdapter()
        ref = await a.write_chunk("PCHK:2:test123:0:0:1:dGVzdA==")
        assert ref.adapter_name == "estuary-note"
        out = await a.read_chunk(ref)
        assert out == "PCHK:2:test123:0:0:1:dGVzdA=="
        ok = await a.delete_chunk(ref)
        assert ok
    asyncio.run(_run())


@pytest.mark.skipif(not os.getenv("ESTUARY_TOKEN"), reason="ESTUARY_TOKEN not set")


def test_estuary_note_health():
    async def _run():
        a = EstuaryNoteAdapter()
        assert await a.health_check()
    asyncio.run(_run())
